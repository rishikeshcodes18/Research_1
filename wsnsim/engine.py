import functools
from collections.abc import Callable, Iterator

import numpy as np
from numba import njit
from pydantic import BaseModel, ConfigDict

from wsnsim.field import FieldData
from wsnsim.network import Nodes
from wsnsim.routing import Costs, send_packets, update_record
from wsnsim.sending import decide_sends, first_packet_rounds, paper_rule
from wsnsim.settings import FieldSize, Paper


class Block(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    first_round: int
    alive: np.ndarray
    sends: np.ndarray
    delivered: np.ndarray
    record: np.ndarray
    packets_to_bs: np.ndarray
    spent: np.ndarray
    energy: np.ndarray
    death_round: np.ndarray
    capped: bool


@njit(cache=True)
def make_readings(
    truth: np.ndarray,
    region: np.ndarray,
    offset: np.ndarray,
    noise_spread: np.ndarray,
    draws: np.ndarray,
    readings: np.ndarray,
) -> None:
    for node in range(len(region)):
        for q in range(readings.shape[1]):
            error = offset[node, q] + noise_spread[node, q] * draws[node, q]
            readings[node, q] = truth[region[node], q] + error


@njit(cache=True)
def spend_energy(
    round_number: int,
    cost: np.ndarray,
    energy: np.ndarray,
    alive: np.ndarray,
    death_round: np.ndarray,
) -> float:
    for node in range(len(energy)):
        energy[node] -= cost[node]
        if alive[node] and energy[node] <= 0.0:
            alive[node] = False
            death_round[node] = round_number
    return cost.sum()


@njit(cache=True)
def start_round(
    number: int,
    t: int,
    nodes: tuple,
    rule: tuple,
    state: tuple,
    inputs: tuple,
    work: tuple,
) -> None:
    region, offset, noise_spread = nodes[2], nodes[5], nodes[6]
    alive, last_sent, last_round, record = state[1], state[3], state[4], state[5]
    truth, noise_draws = inputs[0], inputs[1]
    readings, sends = work[0], work[1]
    make_readings(truth[t], region, offset, noise_spread, noise_draws[t], readings)
    if number == 1:
        last_sent[:] = readings
        record[:] = readings
    decide_sends(number, readings, alive, rule, last_sent, last_round, sends)


@njit(cache=True)
def finish_round(
    number: int,
    t: int,
    nodes: tuple,
    side: float,
    forward_always: bool,
    costs: Costs,
    state: tuple,
    work: tuple,
    logs: tuple,
) -> None:
    x, y = nodes[0], nodes[1]
    energy, alive, last_head_round, last_sent, _, record, death_round = state
    _, sends, next_hop, is_head, transmits, cost = work
    alive_log, sends_log, delivered_log, record_log, packets_log, spent_log = logs
    last_head_round[is_head] = number
    send_packets(x, y, side, next_hop, is_head, sends, forward_always, costs, transmits, cost)
    alive_log[t] = alive
    sends_log[t] = sends
    packets_log[t] = update_record(next_hop, sends, transmits, last_sent, record, delivered_log[t])
    record_log[t] = record
    spent_log[t] = spend_energy(number, cost, energy, alive, death_round)


@functools.cache
def build_round_loop(router: Callable) -> Callable:
    @njit
    def run_rounds(
        first_round: int,
        side: float,
        forward_always: bool,
        router_settings: np.ndarray,
        nodes: tuple,
        rule: tuple,
        costs: Costs,
        state: tuple,
        inputs: tuple,
        work: tuple,
        logs: tuple,
    ) -> int:
        x, y, region, node_type, battery, _, _ = nodes
        energy, alive, last_head_round = state[0], state[1], state[2]
        uniform = inputs[2]
        next_hop, is_head = work[2], work[3]
        for t in range(len(uniform)):
            if not np.any(alive):
                return t
            number = first_round + t
            start_round(number, t, nodes, rule, state, inputs, work)
            router(
                number,
                x,
                y,
                region,
                node_type,
                battery,
                energy,
                alive,
                last_head_round,
                uniform[t],
                side,
                router_settings,
                next_hop,
                is_head,
            )
            finish_round(number, t, nodes, side, forward_always, costs, state, work, logs)
        return len(uniform)

    return run_rounds


def new_work(count: int) -> tuple:
    return (
        np.empty((count, 3)),
        np.zeros(count, dtype=np.bool_),
        np.empty(count, dtype=np.int64),
        np.zeros(count, dtype=np.bool_),
        np.zeros(count, dtype=np.bool_),
        np.empty(count),
    )


def new_state(battery: np.ndarray, timer_rounds: int, rng: np.random.Generator) -> tuple:
    count = len(battery)
    return (
        battery.astype(np.float64),
        np.ones(count, dtype=np.bool_),
        np.full(count, -1),
        np.zeros((count, 3)),
        first_packet_rounds(count, timer_rounds, rng),
        np.zeros((count, 3)),
        np.zeros(count, dtype=np.int64),
    )


def new_logs(rounds: int, count: int) -> tuple:
    return (
        np.zeros((rounds, count), dtype=np.bool_),
        np.zeros((rounds, count), dtype=np.bool_),
        np.zeros((rounds, count), dtype=np.bool_),
        np.zeros((rounds, count, 3)),
        np.zeros(rounds, dtype=np.int64),
        np.zeros(rounds),
    )


def make_block(first_round: int, done: int, max_rounds: int, state: tuple, logs: tuple) -> Block:
    energy, alive, death_round = state[0], state[1], state[6].copy()
    capped = bool(first_round + done - 1 == max_rounds and alive.any())
    if capped:
        death_round[alive] = max_rounds
    alive_log, sends_log, delivered_log, record_log, packets_log, spent_log = (
        log[:done] for log in logs
    )
    return Block(
        first_round=first_round,
        alive=alive_log,
        sends=sends_log,
        delivered=delivered_log,
        record=record_log,
        packets_to_bs=packets_log,
        spent=spent_log,
        energy=energy.copy(),
        death_round=death_round,
        capped=capped,
    )


def draw_inputs(
    truth: np.ndarray, count: int, noise_rng: np.random.Generator, router_rng: np.random.Generator
) -> tuple:
    rounds = len(truth)
    return (
        truth,
        noise_rng.standard_normal((rounds, count, 3)),
        router_rng.random((rounds, count)),
    )


def pack_nodes(nodes: Nodes, field: FieldData) -> tuple:
    x, y = (np.ascontiguousarray(nodes.positions[:, axis]) for axis in (0, 1))
    static = (nodes.region, nodes.type_index, nodes.battery)
    return (x, y, *static, field.node_offset, field.node_noise)


def run_blocks(
    paper: Paper,
    field_size: FieldSize,
    nodes: Nodes,
    field: FieldData,
    router: Callable,
    router_settings: np.ndarray,
    forward_always: bool,
    block_rounds: int,
    timer_rng: np.random.Generator,
    noise_rng: np.random.Generator,
    router_rng: np.random.Generator,
) -> Iterator[Block]:
    count = len(nodes.region)
    node_arrays = pack_nodes(nodes, field)
    costs = (paper.packet_bits, paper.e_elec, paper.e_fs, paper.e_amp, paper.e_da)
    rule = paper_rule(paper)
    state = new_state(nodes.battery, paper.timer_rounds, timer_rng)
    run_rounds = build_round_loop(router)
    work = new_work(count)
    max_rounds = field_size.max_rounds
    for first_round in range(1, max_rounds + 1, block_rounds):
        rounds = min(block_rounds, max_rounds - first_round + 1)
        truth = field.truth[first_round - 1 : first_round - 1 + rounds]
        inputs = draw_inputs(truth, count, noise_rng, router_rng)
        logs = new_logs(rounds, count)
        done = run_rounds(
            first_round,
            field_size.side,
            forward_always,
            router_settings,
            node_arrays,
            rule,
            costs,
            state,
            inputs,
            work,
            logs,
        )
        yield make_block(first_round, done, max_rounds, state, logs)
        if not state[1].any():
            return
