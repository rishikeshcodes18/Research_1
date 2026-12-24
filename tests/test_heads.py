from pathlib import Path

import numpy as np
import pytest

from wsnsim.heads import (
    NO_HEAD,
    choose_heads,
    head_limits,
    head_priority,
    high_membership,
    near_membership,
)
from wsnsim.settings import load_settings

PAPER = load_settings(Path(__file__).parents[1] / "config.yaml").paper
SIDE = 100.0
LIMITS = head_limits(PAPER, SIDE)
OUTER, MIDDLE = 0, 1


def heads_for(
    nodes: list[tuple[int, float, float, float]], alive: list[bool] | None = None
) -> list[int]:
    region = np.array([node[0] - 1 for node in nodes])
    positions = np.array([(node[1], node[2]) for node in nodes])
    energy = np.array([node[3] for node in nodes])
    living = np.array(alive if alive is not None else [True] * len(nodes))
    return choose_heads(positions, region, energy, living, SIDE, LIMITS).tolist()


@pytest.mark.parametrize(
    ("row", "distances", "energies"),
    [
        (OUTER, (30.0, 47.0, 60.0), (0.5, 0.3, 0.1)),
        (MIDDLE, (10.0, 27.0, 40.0), (0.8, 0.5, 0.2)),
    ],
)
def test_all_nine_class_pairs(
    row: int, distances: tuple[float, ...], energies: tuple[float, ...]
) -> None:
    table = [[head_priority(d, e, LIMITS[row]) for e in energies] for d in distances]
    assert table == [[1, 2, 6], [3, 4, 7], [5, 8, 9]]


def test_class_limits_are_inclusive() -> None:
    assert head_priority(40.0, 0.42, LIMITS[OUTER]) == 1
    assert head_priority(55.0, 0.24, LIMITS[OUTER]) == 9


def test_distance_limits_scale_with_side_and_energy_limits_do_not() -> None:
    assert head_limits(PAPER, 200.0).tolist() == [
        [80.0, 110.0, 0.24, 0.42],
        [45.0, 65.0, 0.36, 0.63],
    ]


def test_membership_values_match_fig_5() -> None:
    assert [near_membership(d, 40.0, 55.0) for d in (10.0, 40.0, 55.0, 70.0)] == [1, 1, 0, 0]
    assert near_membership(43.0, 40.0, 55.0) == pytest.approx(0.8)
    assert [high_membership(e, 0.24, 0.42) for e in (0.1, 0.24, 0.42, 0.5)] == [0, 0, 1, 1]
    assert high_membership(0.33, 0.24, 0.42) == pytest.approx(0.5)


def test_tie_goes_to_the_nearer_node() -> None:
    assert heads_for([(5, 60.0, 70.0, 0.8), (5, 50.0, 65.0, 0.8)])[4] == 1


def test_priority_beats_distance() -> None:
    assert heads_for([(5, 50.0, 65.0, 0.2), (5, 60.0, 70.0, 0.8)])[4] == 1


def test_equal_distance_goes_to_more_energy_then_lower_index() -> None:
    assert heads_for([(5, 45.0, 65.0, 0.7), (5, 55.0, 65.0, 0.8)])[4] == 1
    assert heads_for([(5, 45.0, 65.0, 0.8), (5, 55.0, 65.0, 0.8)])[4] == 0


def test_outer_region_measures_to_the_head_it_passes_to() -> None:
    nodes = [(1, 45.0, 90.0, 0.5), (1, 75.0, 90.0, 0.5), (5, 78.0, 70.0, 0.8)]
    assert heads_for(nodes)[0] == 1


def test_outer_region_measures_to_the_base_station_without_a_middle_head() -> None:
    nodes = [(1, 45.0, 90.0, 0.5), (1, 75.0, 90.0, 0.5), (5, 78.0, 70.0, 0.8)]
    heads = heads_for(nodes, alive=[True, True, False])
    assert heads[0] == 0
    assert heads[4] == NO_HEAD


def test_dead_nodes_and_region_9_get_no_head() -> None:
    heads = heads_for([(9, 50.0, 50.0, 0.3), (6, 40.0, 30.0, 0.8)], alive=[True, False])
    assert heads == [NO_HEAD] * 9
