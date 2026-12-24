from pathlib import Path

import numpy as np
import pytest

from wsnsim.network import Nodes, place_nodes
from wsnsim.settings import FieldSize, load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")

REGION_BOXES = [
    ((0.2, 0.8), (1.0, 1.0)),
    ((0.0, 0.0), (0.8, 0.2)),
    ((0.0, 0.2), (0.2, 1.0)),
    ((0.8, 0.0), (1.0, 0.8)),
    ((0.4, 0.6), (0.8, 0.8)),
    ((0.2, 0.2), (0.6, 0.4)),
    ((0.2, 0.4), (0.4, 0.8)),
    ((0.6, 0.2), (0.8, 0.6)),
    ((0.4, 0.4), (0.6, 0.6)),
]


def place(field_size: FieldSize, seed: int) -> Nodes:
    return place_nodes(SETTINGS.paper, field_size, np.random.default_rng(seed))


@pytest.mark.parametrize(
    ("field_size", "counts", "total_joules"),
    [
        (SETTINGS.network.match_field, [10] * 4 + [6] * 4 + [36], 56.4),
        (SETTINGS.network.main_field, [40] * 4 + [24] * 4 + [144], 225.6),
    ],
)
def test_counts_regions_and_battery(
    field_size: FieldSize, counts: list[int], total_joules: float
) -> None:
    nodes = place(field_size, 1)
    assert len(nodes.positions) == sum(counts)
    assert np.bincount(nodes.region).tolist() == counts
    assert np.all(np.diff(nodes.region) >= 0)
    assert nodes.battery.sum() == pytest.approx(total_joules)
    for index, (lower, upper) in enumerate(REGION_BOXES):
        inside = nodes.positions[nodes.region == index]
        assert np.all(inside >= np.array(lower) * field_size.side - 1e-9)
        assert np.all(inside <= np.array(upper) * field_size.side + 1e-9)


def test_battery_follows_the_node_type() -> None:
    nodes = place(SETTINGS.network.match_field, 1)
    assert nodes.type_index[[0, 40, 64]].tolist() == [1, 2, 0]
    assert nodes.battery[[0, 40, 64]].tolist() == [0.6, 0.9, 0.3]


def test_same_seed_gives_identical_positions() -> None:
    field_size = SETTINGS.network.match_field
    first = place(field_size, 5).positions
    assert np.array_equal(first, place(field_size, 5).positions)
    assert not np.array_equal(first, place(field_size, 6).positions)
