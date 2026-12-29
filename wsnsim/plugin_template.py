import numpy as np
from numba import njit

BASE_STATION = -1


@njit(cache=True)
def send_straight_to_base_station(next_hop: np.ndarray, is_head: np.ndarray) -> None:
    next_hop[:] = BASE_STATION
    is_head[:] = False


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
    send_straight_to_base_station(next_hop, is_head)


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
    send_straight_to_base_station(next_hop, is_head)
