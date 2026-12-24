from pathlib import Path

import numpy as np

from wsnsim.routing import regions_router, regions_router_settings
from wsnsim.settings import load_settings

PAPER = load_settings(Path(__file__).parents[1] / "config.yaml").paper
SIDE = 100.0


def route(
    nodes: list[tuple[int, float, float, float]], alive: list[bool] | None = None
) -> tuple[list[int], list[bool]]:
    count = len(nodes)
    region = np.array([node[0] - 1 for node in nodes])
    x = np.array([node[1] for node in nodes])
    y = np.array([node[2] for node in nodes])
    energy = np.array([node[3] for node in nodes])
    next_hop = np.full(count, 99)
    is_head = np.ones(count, dtype=np.bool_)
    regions_router(
        1,
        x,
        y,
        region,
        np.zeros(count, dtype=np.int64),
        energy.copy(),
        energy,
        np.array(alive or [True] * count),
        np.full(count, -1),
        np.zeros(count),
        SIDE,
        regions_router_settings(PAPER, SIDE),
        next_hop,
        is_head,
    )
    return next_hop.tolist(), is_head.tolist()


NODES = [
    (1, 60.0, 90.0, 0.6),
    (1, 30.0, 90.0, 0.6),
    (5, 60.0, 70.0, 0.9),
    (5, 75.0, 75.0, 0.9),
    (9, 50.0, 50.0, 0.3),
    (9, 45.0, 45.0, 0.3),
]
HEADS = [True, False, True, False, False, False]


def test_members_go_to_their_head_and_heads_go_on() -> None:
    next_hop, is_head = route(NODES)
    assert is_head == HEADS
    assert next_hop == [2, 0, -1, 2, -1, -1]


def test_outer_head_goes_to_the_base_station_without_a_living_middle_node() -> None:
    next_hop, is_head = route(NODES, alive=[True, True, False, False, True, True])
    assert next_hop == [-1, 0, -1, -1, -1, -1]
    assert is_head == [True, False, False, False, False, False]
