import numpy as np
from numba import njit

from wsnsim.settings import Paper

PaperRule = tuple[np.ndarray, np.ndarray, int]


def paper_rule(paper: Paper) -> PaperRule:
    rigid = np.array((paper.rigid_temperature, paper.rigid_moisture, paper.rigid_humidity))
    return rigid, np.array(paper.mild_limits), paper.timer_rounds


def first_packet_rounds(nodes: int, timer_rounds: int, rng: np.random.Generator) -> np.ndarray:
    return -np.floor(rng.random(nodes) * timer_rounds).astype(np.int64)


@njit(cache=True)
def decide_sends(
    round_number: int,
    readings: np.ndarray,
    alive: np.ndarray,
    rule: PaperRule,
    last_sent: np.ndarray,
    last_round: np.ndarray,
    sends: np.ndarray,
) -> None:
    rigid, mild_limits, timer_rounds = rule
    for node in range(len(alive)):
        sends[node] = False
        if not alive[node]:
            continue
        temperature, moisture, humidity = readings[node, 0], readings[node, 1], readings[node, 2]
        crossed = temperature >= rigid[0] or moisture <= rigid[1] or humidity <= rigid[2]
        changed = np.any(np.abs(readings[node] - last_sent[node]) >= mild_limits)
        due = round_number - last_round[node] >= timer_rounds
        if crossed or changed or due:
            sends[node] = True
            last_sent[node] = readings[node]
            last_round[node] = round_number
