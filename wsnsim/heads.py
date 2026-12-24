import math

import numpy as np
from numba import njit

from wsnsim.network import BASE_STATION, REGION_PASSES_TO
from wsnsim.settings import HeadThresholds, Paper

NO_HEAD = -1
PAPER_LIMITS_SIDE = 100.0
MIDDLE_REGIONS = (4, 5, 6, 7)
OUTER_REGIONS = (0, 1, 2, 3)
PRIORITY_BY_DISTANCE_AND_ENERGY = np.array(((1, 2, 6), (3, 4, 7), (5, 8, 9)))


def head_limits(paper: Paper, side: float) -> np.ndarray:
    def row(limits: HeadThresholds) -> tuple[float, float, float, float]:
        scale = side / PAPER_LIMITS_SIDE
        return (limits.near_max * scale, limits.far_min * scale, limits.low_max, limits.high_min)

    return np.array((row(paper.outer_heads), row(paper.middle_heads)))


def near_membership(distance: float, near_max: float, far_min: float) -> float:
    if distance <= near_max:
        return 1.0
    if distance >= far_min:
        return 0.0
    return (far_min - distance) / (far_min - near_max)


def high_membership(energy: float, low_max: float, high_min: float) -> float:
    if energy <= low_max:
        return 0.0
    if energy >= high_min:
        return 1.0
    return (energy - low_max) / (high_min - low_max)


@njit(cache=True)
def head_priority(distance: float, energy: float, limits: np.ndarray) -> int:
    near_max, far_min, low_max, high_min = limits
    distance_class = 0 if distance <= near_max else 2 if distance >= far_min else 1
    energy_class = 0 if energy >= high_min else 2 if energy <= low_max else 1
    return PRIORITY_BY_DISTANCE_AND_ENERGY[distance_class, energy_class]


@njit(cache=True)
def best_in_region(
    region_index: int,
    positions: np.ndarray,
    region: np.ndarray,
    energy: np.ndarray,
    alive: np.ndarray,
    target_x: float,
    target_y: float,
    limits: np.ndarray,
) -> int:
    best = NO_HEAD
    best_rank = (0, 0.0, 0.0)
    for node in range(len(region)):
        if region[node] != region_index or not alive[node]:
            continue
        distance = math.hypot(positions[node, 0] - target_x, positions[node, 1] - target_y)
        rank = (head_priority(distance, energy[node], limits), distance, -energy[node])
        if best == NO_HEAD or rank < best_rank:
            best = node
            best_rank = rank
    return best


@njit(cache=True)
def choose_heads(
    positions: np.ndarray,
    region: np.ndarray,
    energy: np.ndarray,
    alive: np.ndarray,
    side: float,
    limits: np.ndarray,
) -> np.ndarray:
    heads = np.full(len(REGION_PASSES_TO), NO_HEAD)
    for region_index in MIDDLE_REGIONS + OUTER_REGIONS:
        target_x = side / 2
        target_y = side / 2
        passes_to = REGION_PASSES_TO[region_index]
        if passes_to != BASE_STATION and heads[passes_to] != NO_HEAD:
            target_x = positions[heads[passes_to], 0]
            target_y = positions[heads[passes_to], 1]
        heads[region_index] = best_in_region(
            region_index,
            positions,
            region,
            energy,
            alive,
            target_x,
            target_y,
            limits[0 if region_index in OUTER_REGIONS else 1],
        )
    return heads
