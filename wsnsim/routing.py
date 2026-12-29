import functools
import importlib.util
import math
import re
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import numpy as np
from numba import njit

from wsnsim.energy import head_receive_energy, head_send_energy, own_packet_energy
from wsnsim.errors import RouterError
from wsnsim.heads import NO_HEAD, choose_heads, head_limits
from wsnsim.network import BASE_STATION, REGION_PASSES_TO
from wsnsim.settings import Paper, Settings

Costs = tuple[int, float, float, float, float]
ROUTER_NAMES = ("regions", "direct", "leach", "deec")


def regions_router_settings(paper: Paper, side: float) -> np.ndarray:
    return head_limits(paper, side).ravel()


@njit(cache=True)
def regions_router(
    round_number: int,
    x: np.ndarray,
    y: np.ndarray,
    region: np.ndarray,
    node_type: np.ndarray,
    battery: np.ndarray,
    energy: np.ndarray,
    alive: np.ndarray,
    last_head_round: np.ndarray,
    uniform: np.ndarray,
    side: float,
    router_settings: np.ndarray,
    next_hop: np.ndarray,
    is_head: np.ndarray,
) -> None:
    positions = np.column_stack((x, y))
    limits = router_settings.reshape((2, 4))
    heads = choose_heads(positions, region, energy, alive, side, limits)
    for node in range(len(region)):
        next_hop[node] = BASE_STATION
        is_head[node] = False
        if not alive[node]:
            continue
        head = heads[region[node]]
        if head != node:
            next_hop[node] = head
            continue
        is_head[node] = True
        passes_to = REGION_PASSES_TO[region[node]]
        if passes_to != BASE_STATION and heads[passes_to] != NO_HEAD:
            next_hop[node] = heads[passes_to]


@njit(cache=True)
def direct_router(
    round_number: int,
    x: np.ndarray,
    y: np.ndarray,
    region: np.ndarray,
    node_type: np.ndarray,
    battery: np.ndarray,
    energy: np.ndarray,
    alive: np.ndarray,
    last_head_round: np.ndarray,
    uniform: np.ndarray,
    side: float,
    router_settings: np.ndarray,
    next_hop: np.ndarray,
    is_head: np.ndarray,
) -> None:
    next_hop[:] = BASE_STATION
    is_head[:] = False


@functools.cache
def load_plugin(path: Path) -> ModuleType:
    name = "wsnsim_plugin_" + re.sub(r"\W", "_", path.as_posix())
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    writes_bytecode = not sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = not writes_bytecode
    return module


def load_plugin_router(path: Path, function_name: str) -> Callable:
    resolved = path.resolve()
    if not resolved.is_file():
        raise RouterError(f"plug-in file not found: {resolved}, needed for {function_name}")
    router = getattr(load_plugin(resolved), function_name, None)
    if not callable(router):
        raise RouterError(f"no {function_name} function in {resolved}")
    return router


def load_router(name: str, settings: Settings, side: float) -> tuple[Callable, np.ndarray]:
    if name == "regions":
        return regions_router, regions_router_settings(settings.paper, side)
    if name == "direct":
        return direct_router, np.empty(0)
    if name not in ROUTER_NAMES:
        raise RouterError(f"unknown router {name!r}, expected one of {', '.join(ROUTER_NAMES)}")
    head_share = getattr(settings.routing, f"{name}_head_share")
    router = load_plugin_router(settings.engine.plugin_path, f"{name}_router")
    return router, np.array([head_share])


@njit(cache=True)
def send_packet(
    node: int,
    send_cost: float,
    receive_cost: float,
    next_hop: np.ndarray,
    transmits: np.ndarray,
    received: np.ndarray,
    cost: np.ndarray,
) -> None:
    transmits[node] = True
    cost[node] += send_cost
    target = next_hop[node]
    if target != BASE_STATION:
        received[target] += 1
        cost[target] += receive_cost


@njit(cache=True)
def send_packets(
    x: np.ndarray,
    y: np.ndarray,
    side: float,
    next_hop: np.ndarray,
    is_head: np.ndarray,
    sends: np.ndarray,
    forward_always: bool,
    costs: Costs,
    transmits: np.ndarray,
    cost: np.ndarray,
) -> None:
    bits, e_elec, e_fs, e_amp, e_da = costs
    receive_cost = head_receive_energy(bits, e_elec, e_da)
    received = np.zeros(len(x), dtype=np.int64)
    transmits[:] = False
    cost[:] = 0.0
    for stage in range(3):
        for node in range(len(x)):
            target = next_hop[node]
            node_stage = 0 if not is_head[node] else 1 if target != BASE_STATION else 2
            forwards = is_head[node] and forward_always and received[node] > 0
            if node_stage != stage or not (sends[node] or forwards):
                continue
            end_x = side / 2 if target == BASE_STATION else x[target]
            end_y = side / 2 if target == BASE_STATION else y[target]
            distance = math.hypot(x[node] - end_x, y[node] - end_y)
            if is_head[node]:
                send_cost = head_send_energy(distance, bits, e_elec, e_da, e_fs, e_amp)
            else:
                send_cost = own_packet_energy(distance, bits, e_elec, e_fs, e_amp)
            send_packet(node, send_cost, receive_cost, next_hop, transmits, received, cost)


@njit(cache=True)
def update_record(
    next_hop: np.ndarray,
    sends: np.ndarray,
    transmits: np.ndarray,
    values: np.ndarray,
    record: np.ndarray,
    delivered: np.ndarray,
) -> int:
    packets_to_bs = 0
    for node in range(len(next_hop)):
        if transmits[node] and next_hop[node] == BASE_STATION:
            packets_to_bs += 1
        delivered[node] = False
        if not sends[node]:
            continue
        hop = next_hop[node]
        while hop != BASE_STATION and transmits[hop]:
            hop = next_hop[hop]
        if hop == BASE_STATION:
            delivered[node] = True
            record[node] = values[node]
    return packets_to_bs
