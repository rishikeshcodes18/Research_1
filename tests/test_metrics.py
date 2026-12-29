import csv
import math
from pathlib import Path

import numpy as np
import pytest

from wsnsim.engine import Block, run_blocks
from wsnsim.field import FieldData
from wsnsim.metrics import Measured, covered_rounds, measure_run
from wsnsim.network import Nodes
from wsnsim.results import RunRow, write_nodes, write_runs
from wsnsim.routing import regions_router, regions_router_settings
from wsnsim.sending import paper_rule
from wsnsim.settings import FieldSize, load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")
PAPER = SETTINGS.paper
LIMITS = SETTINGS.limits
NETWORK = SETTINGS.network.model_copy(update={"coverage_grid": 2, "covered_share": 0.75})
QUIET = (25.0, 50.0, 60.0)
ROUNDS = 20
DEATHS = (20, 11, 14, 20)
NO_OFFSET = np.zeros((4, 3), dtype=np.float32)


def hand_nodes() -> Nodes:
    return Nodes(
        positions=np.array([(25.0, 25.0), (75.0, 25.0), (75.0, 35.0), (25.0, 95.0)]),
        region=np.array([0, 1, 2, 3]),
        type_index=np.array([0, 1, 1, 2]),
        battery=np.full(4, 0.3),
    )


def hand_truth() -> np.ndarray:
    truth = np.tile(np.array(QUIET, dtype=np.float32), (ROUNDS, 9, 1))
    for round_number in (9, 10, 15):
        truth[round_number - 1, 0, 0] = 35.0
    truth[5 - 1, 0, 1] = 30.0
    truth[10 - 1 : 13, 1, 2] = 30.0
    truth[10 - 1, 2, 1] = 30.0
    truth[9 - 1, 3, 1] = 30.0
    truth[17 - 1, 3, 0] = 35.0
    return truth


def hand_blocks(split: int) -> list[Block]:
    alive = np.arange(1, ROUNDS + 1)[:, None] <= np.array(DEATHS)
    sends = np.zeros((ROUNDS, 4), dtype=np.bool_)
    sends[:13, 0] = True
    record = np.tile(np.array(QUIET), (ROUNDS, 4, 1))
    record[13 - 1, 0, 0] = 35.0
    record[9 - 1, 3, 1] = 30.0
    return [
        Block(
            first_round=part.start + 1,
            alive=alive[part],
            sends=sends[part],
            delivered=sends[part],
            record=record[part],
            packets_to_bs=np.full(len(alive[part]), 2),
            spent=np.zeros(len(alive[part])),
            energy=np.zeros(4),
            death_round=np.array(DEATHS),
            capped=part.stop == ROUNDS,
        )
        for part in (slice(0, split), slice(split, ROUNDS))
    ]


def measure(split: int = 12) -> Measured:
    return measure_run(
        hand_blocks(split),
        hand_nodes(),
        hand_truth(),
        NO_OFFSET,
        100.0,
        PAPER,
        NETWORK,
        LIMITS,
    )


def test_deaths_are_counted_for_all_nodes_and_for_each_type() -> None:
    metrics = measure().metrics
    assert (metrics.first_dead, metrics.half_dead, metrics.all_dead) == (11, 14, 20)
    assert metrics.type_first_dead == (20, 11, 20)
    assert metrics.type_half_dead == (20, 11, 20)
    assert metrics.type_all_dead == (20, 14, 20)


def test_covered_rounds_come_from_the_latest_death_that_reaches_each_cell() -> None:
    measured = measure()
    assert measured.cell_end.tolist() == [[20, 14], [20, 0]]
    assert measured.metrics.covered_rounds == 14
    assert measured.sensing_range.tolist() == [5.0, 15.0, 15.0, 20.0]


def test_covered_rounds_index_of_the_full_grid_is_250() -> None:
    cell_end = np.arange(2500)[::-1].reshape(50, 50)
    assert covered_rounds(cell_end, SETTINGS.network.covered_share) == 250


@pytest.mark.parametrize("split", [1, 9, 10, 12, 19])
def test_caught_events_do_not_depend_on_the_block_border(split: int) -> None:
    metrics = measure(split).metrics
    assert (metrics.events_counted, metrics.events_caught) == (3, 2)
    assert metrics.caught_share == pytest.approx(2 / 3)


def test_errors_send_rate_and_packets_use_living_node_rounds() -> None:
    measured = measure()
    metrics = measured.metrics
    assert metrics.error_temperature == pytest.approx(math.sqrt(500 / 65))
    assert metrics.error_moisture == pytest.approx(math.sqrt(800 / 65))
    assert metrics.error_humidity == pytest.approx(math.sqrt(1800 / 65))
    assert metrics.send_rate == pytest.approx(13 / 65)
    assert metrics.packets_to_bs == 40
    assert measured.capped


@pytest.mark.parametrize(("seen_round", "caught"), [(14, 0), (13, 1)])
def test_record_must_cross_within_four_rounds_after_the_event(seen_round: int, caught: int) -> None:
    truth = np.tile(np.array(QUIET, dtype=np.float32), (ROUNDS, 9, 1))
    truth[9 - 1, 0, 0] = 40.0
    blocks = hand_blocks(12)
    for block in blocks:
        block.record[:] = QUIET
    record_block = blocks[1]
    record_block.record[seen_round - record_block.first_round, 0, 0] = 40.0
    metrics = measure_run(
        blocks, hand_nodes(), truth, NO_OFFSET, 100.0, PAPER, NETWORK, LIMITS
    ).metrics
    assert (metrics.events_counted, metrics.events_caught) == (1, caught)


def test_node_offset_is_part_of_the_true_value() -> None:
    truth = np.tile(np.array(QUIET, dtype=np.float32), (ROUNDS, 9, 1))
    truth[9 - 1, 0, 0] = 30.0
    offset = NO_OFFSET.copy()
    offset[0, 0] = 5.0
    offset[3, 1] = -5.0
    blocks = hand_blocks(12)
    for block in blocks:
        block.record[:] = QUIET
    blocks[0].record[10 - 1, 0, 0] = 35.0
    metrics = measure_run(
        blocks, hand_nodes(), truth, offset, 100.0, PAPER, NETWORK, LIMITS
    ).metrics
    assert (metrics.events_counted, metrics.events_caught) == (1, 1)
    assert metrics.error_temperature == pytest.approx(math.sqrt(575 / 65))
    assert metrics.error_moisture == pytest.approx(math.sqrt(500 / 65))
    assert metrics.error_humidity == 0.0


def test_run_with_no_events_and_no_deaths() -> None:
    nodes = Nodes(
        positions=np.array([(50.0, 50.0)]),
        region=np.array([8]),
        type_index=np.array([0]),
        battery=np.array([0.3]),
    )
    field = FieldData(
        truth=np.tile(np.array(QUIET, dtype=np.float32), (7, 9, 1)),
        node_offset=np.zeros((1, 3), dtype=np.float32),
        node_noise=np.zeros((1, 3), dtype=np.float32),
        events=[],
    )
    blocks = run_blocks(
        PAPER,
        FieldSize(side=100.0, node_multiplier=1, max_rounds=7),
        nodes,
        field,
        paper_rule(PAPER),
        regions_router,
        regions_router_settings(PAPER, 100.0),
        False,
        3,
        np.random.default_rng(1),
        np.random.default_rng(2),
        np.random.default_rng(3),
    )
    measured = measure_run(
        blocks, nodes, field.truth, field.node_offset, 100.0, PAPER, NETWORK, LIMITS
    )
    metrics = measured.metrics
    assert measured.capped
    assert (metrics.first_dead, metrics.half_dead, metrics.all_dead) == (7, 7, 7)
    assert metrics.type_all_dead == (7, None, None)
    assert (metrics.events_counted, metrics.caught_share) == (0, 1.0)
    assert metrics.error_temperature == 0.0


def test_saved_files_hold_the_row_and_the_nodes(tmp_path: Path) -> None:
    measured = measure()
    row = RunRow(
        experiment="trial",
        router="regions",
        sending_rule="paper",
        forwarding="own_trigger",
        scenario="good",
        side=100.0,
        seed=5,
        capped=measured.capped,
        **measured.metrics.model_dump(),
    )
    with write_runs(tmp_path, "trial", [row]).open(encoding="utf-8", newline="") as file:
        saved = list(csv.DictReader(file))
    assert len(saved) == 1
    assert list(saved[0])[:8] == [
        "experiment",
        "router",
        "sending_rule",
        "forwarding",
        "scenario",
        "side",
        "seed",
        "capped",
    ]
    assert saved[0]["covered_rounds"] == "14"
    assert saved[0]["type_all_dead_1"] == "14"
    path = write_nodes(tmp_path, row, hand_nodes(), measured)
    assert path == tmp_path / "trial" / "nodes_regions_paper_own_trigger_good_5.npz"
    with np.load(path) as nodes_file:
        assert sorted(nodes_file.files) == [
            "cell_end",
            "death_round",
            "node_type",
            "sensing_range",
            "x",
            "y",
        ]
        assert nodes_file["death_round"].tolist() == list(DEATHS)
        assert nodes_file["cell_end"].tolist() == [[20, 14], [20, 0]]
        assert nodes_file["y"].tolist() == [25.0, 25.0, 35.0, 95.0]
