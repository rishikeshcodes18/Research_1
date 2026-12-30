import numpy as np
from numba import njit

from wsnsim.hesitation import hesitation, update_noise_variance, window_length
from wsnsim.settings import Paper, Sending

SendRule = tuple[np.ndarray, np.ndarray, int, int, bool, bool, float, int, int, float]
SendMemory = tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
NOISE_READINGS = 3


def rigid_limits(paper: Paper) -> np.ndarray:
    return np.array((paper.rigid_temperature, paper.rigid_moisture, paper.rigid_humidity))


def paper_rule(paper: Paper) -> SendRule:
    limits = rigid_limits(paper), np.array(paper.mild_limits)
    return *limits, paper.timer_rounds, 1, True, False, 0.0, 0, 0, 0.0


def every_round_rule(paper: Paper) -> SendRule:
    rule = paper_rule(paper)
    return *rule[:2], 1, *rule[3:]


def plain_rule(paper: Paper, sending: Sending) -> SendRule:
    plain = sending.plain
    window = min(plain.window, sending.reading_memory)
    limits = rigid_limits(paper), np.array(plain.mild_limits)
    return *limits, plain.timer_rounds, window, False, False, 0.0, 0, 0, 0.0


def hesitant_rule(paper: Paper, sending: Sending) -> SendRule:
    hesitant = sending.hesitant
    longest_window = min(hesitant.max_window + 1, sending.reading_memory)
    return (
        rigid_limits(paper),
        np.array(hesitant.mild_limits),
        hesitant.timer_rounds,
        longest_window,
        False,
        True,
        hesitant.noise_factor,
        hesitant.max_window,
        sending.noise_warmup_rounds,
        sending.noise_weight,
    )


def first_packet_rounds(nodes: int, timer_rounds: int, rng: np.random.Generator) -> np.ndarray:
    return -np.floor(rng.random(nodes) * timer_rounds).astype(np.int64)


def new_send_memory(nodes: int, rule: SendRule, rng: np.random.Generator) -> SendMemory:
    timer_rounds, longest_window = rule[2], rule[3]
    return (
        first_packet_rounds(nodes, timer_rounds, rng),
        np.zeros((nodes, 3), dtype=np.bool_),
        np.zeros((nodes, max(longest_window, NOISE_READINGS), 3)),
        np.zeros((nodes, 3)),
    )


@njit(cache=True)
def average_readings(
    history: np.ndarray, round_number: int, windows: np.ndarray, v: np.ndarray
) -> None:
    capacity = len(history)
    for q in range(len(v)):
        count = min(windows[q], round_number, capacity)
        total = 0.0
        for back in range(count):
            total += history[(round_number - 1 - back) % capacity, q]
        v[q] = total / count


@njit(cache=True)
def choose_windows(
    round_number: int,
    history: np.ndarray,
    noise_variance: np.ndarray,
    rule: SendRule,
    windows: np.ndarray,
) -> None:
    _, mild_limits, _, longest_window, _, hesitant, noise_factor, max_window, warmup, weight = rule
    if not hesitant:
        windows[:] = longest_window
        return
    update_noise_variance(round_number, history, noise_variance, warmup, weight)
    for q in range(len(windows)):
        noise = np.sqrt(noise_variance[q])
        hesitancy = hesitation(noise, noise_factor, mild_limits[q])
        windows[q] = min(window_length(hesitancy, max_window), longest_window)


@njit(cache=True)
def decide_sends(
    round_number: int,
    readings: np.ndarray,
    alive: np.ndarray,
    rule: SendRule,
    last_sent: np.ndarray,
    memory: SendMemory,
    sends: np.ndarray,
) -> None:
    rigid, mild_limits, timer_rounds, repeat_while_crossed = rule[0], rule[1], rule[2], rule[4]
    last_round, crossed_flags, history, noise_variance = memory
    v = np.empty(3)
    windows = np.empty(3, dtype=np.int64)
    crossed = np.empty(3, dtype=np.bool_)
    for node in range(len(alive)):
        sends[node] = False
        if not alive[node]:
            continue
        history[node, (round_number - 1) % history.shape[1]] = readings[node]
        choose_windows(round_number, history[node], noise_variance[node], rule, windows)
        average_readings(history[node], round_number, windows, v)
        crossed[0] = v[0] >= rigid[0]
        crossed[1] = v[1] <= rigid[1]
        crossed[2] = v[2] <= rigid[2]
        if repeat_while_crossed:
            limit = crossed[0] or crossed[1] or crossed[2]
        else:
            limit = (
                crossed[0] != crossed_flags[node, 0]
                or crossed[1] != crossed_flags[node, 1]
                or crossed[2] != crossed_flags[node, 2]
            )
        changed = np.any(np.abs(v - last_sent[node]) >= mild_limits)
        due = round_number - last_round[node] >= timer_rounds
        if limit or changed or due:
            sends[node] = True
            last_sent[node] = v
            last_round[node] = round_number
            crossed_flags[node, 0] = crossed[0]
            crossed_flags[node, 1] = crossed[1]
            crossed_flags[node, 2] = crossed[2]
