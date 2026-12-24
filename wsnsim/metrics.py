import math
from collections.abc import Iterable

import numpy as np
from numba import njit
from pydantic import BaseModel, ConfigDict

from wsnsim.engine import Block
from wsnsim.network import Nodes
from wsnsim.sending import paper_rule
from wsnsim.settings import LimitSettings, Network, Paper

PerType = tuple[int | None, int | None, int | None]


class Metrics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    first_dead: int
    half_dead: int
    all_dead: int
    type_first_dead: PerType
    type_half_dead: PerType
    type_all_dead: PerType
    packets_to_bs: int
    covered_rounds: int
    events_counted: int
    events_caught: int
    caught_share: float
    error_temperature: float
    error_moisture: float
    error_humidity: float
    send_rate: float


class Measured(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid", frozen=True)

    metrics: Metrics
    capped: bool
    sensing_range: np.ndarray
    death_round: np.ndarray
    cell_end: np.ndarray


@njit(cache=True)
def is_crossed(value: float, quantity: int, rigid: np.ndarray) -> bool:
    if quantity == 0:
        return value >= rigid[0]
    return value <= rigid[quantity]


@njit(cache=True)
def follow_event(
    t: int,
    onset: bool,
    seen: bool,
    pending: np.ndarray,
    events: np.ndarray,
) -> None:
    slots = len(pending)
    if onset:
        pending[t % slots] = True
    if seen:
        found = pending.sum()
        events[0] += found
        events[1] += found
        pending[:] = False
    elif pending[(t + 1) % slots]:
        events[0] += 1
        pending[(t + 1) % slots] = False


@njit(cache=True)
def tally_block(
    first_round: int,
    alive: np.ndarray,
    sends: np.ndarray,
    record: np.ndarray,
    truth: np.ndarray,
    node_offset: np.ndarray,
    region: np.ndarray,
    rigid: np.ndarray,
    normal_rounds: int,
    normal_streak: np.ndarray,
    pending: np.ndarray,
    squared: np.ndarray,
    events: np.ndarray,
    node_rounds: np.ndarray,
) -> None:
    for t in range(len(alive)):
        for node in range(len(region)):
            if not alive[t, node]:
                pending[node] = False
                continue
            node_rounds[0] += 1
            node_rounds[1] += sends[t, node]
            for q in range(3):
                true_value = float(truth[t, region[node], q]) + float(node_offset[node, q])
                squared[q] += (record[t, node, q] - true_value) ** 2
                crossed = is_crossed(true_value, q, rigid)
                onset = crossed and normal_streak[node, q] >= normal_rounds
                normal_streak[node, q] = 0 if crossed else normal_streak[node, q] + 1
                seen = is_crossed(record[t, node, q], q, rigid)
                follow_event(first_round + t, onset, seen, pending[node, q], events)


@njit(cache=True)
def find_cell_ends(
    x: np.ndarray,
    y: np.ndarray,
    reach: np.ndarray,
    death_round: np.ndarray,
    side: float,
    grid: int,
) -> np.ndarray:
    cell_end = np.zeros((grid, grid), dtype=np.int64)
    for row in range(grid):
        for column in range(grid):
            centre_x = (column + 0.5) * side / grid
            centre_y = (row + 0.5) * side / grid
            for node in range(len(x)):
                if math.hypot(x[node] - centre_x, y[node] - centre_y) <= reach[node]:
                    cell_end[row, column] = max(cell_end[row, column], death_round[node])
    return cell_end


def covered_rounds(cell_end: np.ndarray, covered_share: float) -> int:
    uncovered = math.floor(round((1.0 - covered_share) * cell_end.size, 6))
    return int(np.sort(cell_end, axis=None)[min(uncovered, cell_end.size - 1)])


def death_rounds(death_round: np.ndarray) -> tuple[int, int, int]:
    ordered = np.sort(death_round)
    return int(ordered[0]), int(ordered[math.ceil(len(ordered) / 2) - 1]), int(ordered[-1])


def death_metrics(death_round: np.ndarray, type_index: np.ndarray) -> dict:
    first, half, last = death_rounds(death_round)
    by_type = [
        death_rounds(death_round[type_index == kind])
        if np.any(type_index == kind)
        else (None, None, None)
        for kind in range(3)
    ]
    type_first, type_half, type_last = zip(*by_type, strict=True)
    return {
        "first_dead": first,
        "half_dead": half,
        "all_dead": last,
        "type_first_dead": type_first,
        "type_half_dead": type_half,
        "type_all_dead": type_last,
    }


def tally_run(
    blocks: Iterable[Block],
    region: np.ndarray,
    truth: np.ndarray,
    node_offset: np.ndarray,
    paper: Paper,
    limits: LimitSettings,
) -> tuple[Block, dict]:
    count = len(region)
    rigid = paper_rule(paper)[0]
    normal_streak = np.zeros((count, 3), dtype=np.int64)
    pending = np.zeros((count, 3, limits.caught_within_rounds + 1), dtype=np.bool_)
    squared = np.zeros(3)
    events = np.zeros(2, dtype=np.int64)
    node_rounds = np.zeros(2, dtype=np.int64)
    packets = 0
    for block in blocks:
        start = block.first_round - 1
        tally_block(
            block.first_round,
            block.alive,
            block.sends,
            block.record,
            truth[start : start + len(block.alive)],
            node_offset,
            region,
            rigid,
            limits.normal_rounds_before_event,
            normal_streak,
            pending,
            squared,
            events,
            node_rounds,
        )
        packets += int(block.packets_to_bs.sum())
    errors = np.sqrt(squared / node_rounds[0])
    counted, caught = int(events[0]), int(events[1])
    return block, {
        "packets_to_bs": packets,
        "events_counted": counted,
        "events_caught": caught,
        "caught_share": caught / counted if counted else 1.0,
        "error_temperature": float(errors[0]),
        "error_moisture": float(errors[1]),
        "error_humidity": float(errors[2]),
        "send_rate": float(node_rounds[1] / node_rounds[0]),
    }


def measure_run(
    blocks: Iterable[Block],
    nodes: Nodes,
    truth: np.ndarray,
    node_offset: np.ndarray,
    side: float,
    paper: Paper,
    network: Network,
    limits: LimitSettings,
) -> Measured:
    last, tallies = tally_run(blocks, nodes.region, truth, node_offset, paper, limits)
    reach = np.array(network.sensing_range)[nodes.type_index]
    x, y = (np.ascontiguousarray(nodes.positions[:, axis]) for axis in (0, 1))
    cell_end = find_cell_ends(x, y, reach, last.death_round, side, network.coverage_grid)
    metrics = Metrics(
        **death_metrics(last.death_round, nodes.type_index),
        **tallies,
        covered_rounds=covered_rounds(cell_end, network.covered_share),
    )
    return Measured(
        metrics=metrics,
        capped=last.capped,
        sensing_range=reach,
        death_round=last.death_round,
        cell_end=cell_end,
    )
