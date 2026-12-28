import math

import numpy as np
from numba import njit

BASE_STATION = -1


@njit(cache=True)
def assign_nearest_head(
    x: np.ndarray,
    y: np.ndarray,
    alive: np.ndarray,
    next_hop: np.ndarray,
    is_head: np.ndarray,
) -> None:
    count = len(alive)
    for node in range(count):
        if not alive[node] or is_head[node]:
            continue
        best_head = BASE_STATION
        best_distance = math.inf
        for candidate in range(count):
            if not is_head[candidate]:
                continue
            distance = math.hypot(x[node] - x[candidate], y[node] - y[candidate])
            if best_head == BASE_STATION or distance < best_distance:
                best_head = candidate
                best_distance = distance
        next_hop[node] = best_head


@njit(cache=True)
def leach_threshold(round_number: int, head_share: float) -> tuple[float, int]:
    if head_share <= 0.0:
        return 0.0, 0
    if head_share >= 1.0:
        return 1.0, (round_number - 1)
    epoch = max(1, round(1.0 / head_share))
    zero_based = round_number - 1
    step = zero_based % epoch
    epoch_start = (zero_based // epoch) * epoch
    if step == epoch - 1:
        return 1.0, epoch_start
    denominator = 1.0 - head_share * step
    if denominator <= 0.0:
        return 1.0, epoch_start
    return min(1.0, head_share / denominator), epoch_start


@njit(cache=True)
def leach_router(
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
    head_share = router_settings[0]
    threshold, epoch_start = leach_threshold(round_number, head_share)
    head_count = 0
    for node in range(len(alive)):
        next_hop[node] = BASE_STATION
        is_head[node] = False
        if not alive[node]:
            continue
        eligible = last_head_round[node] <= epoch_start
        if threshold > 0.0 and eligible and uniform[node] < threshold:
            is_head[node] = True
            head_count += 1
    if head_count > 0:
        assign_nearest_head(x, y, alive, next_hop, is_head)


@njit(cache=True)
def average_alive_energy(energy: np.ndarray, alive: np.ndarray) -> float:
    total = 0.0
    alive_count = 0
    for node in range(len(alive)):
        if alive[node]:
            total += energy[node]
            alive_count += 1
    if alive_count == 0:
        return 0.0
    return total / alive_count


@njit(cache=True)
def deec_threshold(round_number: int, node_probability: float) -> tuple[float, int]:
    if node_probability <= 0.0:
        return 0.0, 0
    if node_probability >= 1.0:
        return 1.0, (round_number - 1)
    epoch = max(1, math.floor(1.0 / node_probability))
    zero_based = round_number - 1
    step = zero_based % epoch
    epoch_start = (zero_based // epoch) * epoch
    if step == epoch - 1:
        return 1.0, epoch_start
    denominator = 1.0 - node_probability * step
    if denominator <= 0.0:
        return 1.0, epoch_start
    return min(1.0, node_probability / denominator), epoch_start


@njit(cache=True)
def deec_router(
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
    p_opt = router_settings[0]
    avg_energy = average_alive_energy(energy, alive)
    head_count = 0
    for node in range(len(alive)):
        next_hop[node] = BASE_STATION
        is_head[node] = False
        if not alive[node] or p_opt <= 0.0 or avg_energy <= 0.0 or energy[node] <= 0.0:
            continue
        node_probability = p_opt * (energy[node] / avg_energy)
        threshold, epoch_start = deec_threshold(round_number, node_probability)
        eligible = last_head_round[node] <= epoch_start
        if threshold > 0.0 and eligible and uniform[node] < threshold:
            is_head[node] = True
            head_count += 1
    if head_count > 0:
        assign_nearest_head(x, y, alive, next_hop, is_head)
