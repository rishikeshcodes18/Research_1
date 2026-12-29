from pathlib import Path

import numpy as np
import pytest

from wsnsim.engine import Block, run_blocks
from wsnsim.field import FieldData, build_field_config, load_field
from wsnsim.network import Nodes, place_nodes
from wsnsim.routing import regions_router, regions_router_settings
from wsnsim.sending import SendRule, hesitant_rule, paper_rule, plain_rule
from wsnsim.settings import FieldSize, Paper, load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")
PAPER = SETTINGS.paper
EVERY_ROUND = PAPER.model_copy(update={"timer_rounds": 1})
NEVER_DUE = PAPER.model_copy(update={"timer_rounds": 10**9})
QUIET = (25.0, 50.0, 60.0)
HOT = (40.0, 50.0, 60.0)


def size(max_rounds: int) -> FieldSize:
    return FieldSize(side=100.0, node_multiplier=1, max_rounds=max_rounds)


def hand_nodes(nodes: list[tuple[int, float, float, float]]) -> Nodes:
    return Nodes(
        positions=np.array([(node[1], node[2]) for node in nodes]),
        region=np.array([node[0] - 1 for node in nodes]),
        type_index=np.zeros(len(nodes), dtype=np.int64),
        battery=np.array([node[3] for node in nodes]),
    )


def hand_field(rounds: int, offsets: list[tuple[float, float, float]]) -> FieldData:
    return FieldData(
        truth=np.tile(np.array(QUIET, dtype=np.float32), (rounds, 9, 1)),
        node_offset=np.array(offsets, dtype=np.float32) - np.array(QUIET, dtype=np.float32),
        node_noise=np.zeros((len(offsets), 3), dtype=np.float32),
        events=[],
    )


def run(
    nodes: Nodes,
    field: FieldData,
    rounds: int,
    paper: Paper = PAPER,
    forward_always: bool = False,
    block_rounds: int = 500,
    seed: int = 1,
    timer_rng: np.random.Generator | None = None,
    router_rng: np.random.Generator | None = None,
    rule: SendRule | None = None,
) -> list[Block]:
    settings = regions_router_settings(paper, 100.0)
    return list(
        run_blocks(
            paper,
            size(rounds),
            nodes,
            field,
            rule or paper_rule(paper),
            regions_router,
            settings,
            forward_always,
            block_rounds,
            timer_rng or np.random.default_rng([seed, 1]),
            np.random.default_rng([seed, 3]),
            router_rng or np.random.default_rng([seed, 4]),
        )
    )


def joined(blocks: list[Block], name: str) -> np.ndarray:
    return np.concatenate([getattr(block, name) for block in blocks])


def small_run(
    forward_always: bool,
    rounds: int,
    block_rounds: int = 500,
    router_rng: np.random.Generator | None = None,
    rule: SendRule | None = None,
) -> list[Block]:
    config = build_field_config(SETTINGS.field, PAPER, size(rounds), SETTINGS.scenarios.good)
    placement_rng = np.random.default_rng([3, 1])
    nodes = place_nodes(PAPER, size(rounds), placement_rng)
    return run(
        nodes,
        load_field(config, 3),
        rounds,
        forward_always=forward_always,
        block_rounds=block_rounds,
        seed=3,
        timer_rng=placement_rng,
        router_rng=router_rng,
        rule=rule,
    )


@pytest.mark.parametrize("forward_always", [False, True])
def test_energy_spent_plus_energy_left_is_the_starting_total(forward_always: bool) -> None:
    blocks = small_run(forward_always, 6000)
    total = 56.4
    spent = 0.0
    for block in blocks:
        spent += block.spent.sum()
        assert spent + block.energy.sum() == pytest.approx(total, abs=1e-9, rel=0)
    assert np.any(blocks[-1].energy <= 0)


@pytest.mark.parametrize(
    "layout",
    [[(9, 51.0, 50.0, 0.3)], [(5, 60.0, 70.0, 0.9), (5, 59.0, 70.0, 0.3)]],
    ids=["sends to the base station", "sends to a cluster head"],
)
def test_weak_node_that_sends_every_round_dies_by_round_1500(
    layout: list[tuple[int, float, float, float]],
) -> None:
    field = hand_field(1600, [HOT] * len(layout))
    blocks = run(hand_nodes(layout), field, 1600, paper=EVERY_ROUND)
    assert 0 < blocks[-1].death_round[-1] <= 1500


def test_dead_node_stops_and_run_ends_when_all_are_dead() -> None:
    nodes = hand_nodes([(9, 50.0, 50.0, 1e-3), (9, 51.0, 50.0, 5e-4)])
    blocks = run(nodes, hand_field(100, [HOT, HOT]), 100, block_rounds=4)
    death = blocks[-1].death_round
    alive = joined(blocks, "alive")
    assert not blocks[-1].capped
    assert len(alive) == death.max() < 100
    for node in range(2):
        assert alive[: death[node], node].all()
        assert not alive[death[node] :, node].any()
        assert not joined(blocks, "delivered")[death[node] :, node].any()


def test_living_nodes_get_max_rounds_when_the_run_is_capped() -> None:
    nodes = hand_nodes([(9, 50.0, 50.0, 0.3)])
    blocks = run(nodes, hand_field(7, [QUIET]), 7, block_rounds=3)
    assert [block.capped for block in blocks] == [False, False, True]
    assert [len(block.alive) for block in blocks] == [3, 3, 1]
    assert blocks[-1].death_round.tolist() == [7]


HEAD = (5, 60.0, 70.0, 0.9)
LEFT = (5, 50.0, 70.0, 0.3)
RIGHT = (5, 70.0, 70.0, 0.3)
MEMBER_JOULES = 4000 * 50e-9 + 10e-12 * 4000 * 10**2
RECEIVE_JOULES = 4000 * 55e-9
HEAD_SEND_JOULES = 4000 * 55e-9 + 10e-12 * 4000 * (10**2 + 20**2)


@pytest.mark.parametrize(("forward_always", "arrives"), [(False, False), (True, True)])
def test_quiet_head_forwards_only_under_always(forward_always: bool, arrives: bool) -> None:
    block = run(
        hand_nodes([HEAD, LEFT]),
        hand_field(1, [QUIET, HOT]),
        1,
        paper=NEVER_DUE,
        forward_always=forward_always,
    )[0]
    assert block.sends.tolist() == [[False, True]]
    assert block.delivered.tolist() == [[False, arrives]]
    assert block.packets_to_bs.tolist() == [int(arrives)]
    head = RECEIVE_JOULES + (HEAD_SEND_JOULES if arrives else 0.0)
    assert 0.9 - block.energy[0] == pytest.approx(head)
    assert 0.3 - block.energy[1] == pytest.approx(MEMBER_JOULES)


def test_head_pays_for_each_packet_and_sends_one() -> None:
    block = run(hand_nodes([HEAD, LEFT, RIGHT]), hand_field(1, [HOT] * 3), 1)[0]
    assert block.delivered.all()
    assert block.packets_to_bs.tolist() == [1]
    assert block.spent[0] == pytest.approx(HEAD_SEND_JOULES + 2 * (MEMBER_JOULES + RECEIVE_JOULES))


@pytest.mark.parametrize(("middle_offset", "arrives"), [(QUIET, False), (HOT, True)])
def test_reading_reaches_the_base_station_only_when_every_hop_sends(
    middle_offset: tuple[float, float, float], arrives: bool
) -> None:
    nodes = hand_nodes([(1, 60.0, 90.0, 0.6), (5, 60.0, 70.0, 0.9)])
    block = run(nodes, hand_field(1, [HOT, middle_offset]), 1, paper=NEVER_DUE)[0]
    assert block.delivered[0].tolist() == [arrives, arrives]
    assert 0.9 - block.energy[1] == pytest.approx(
        RECEIVE_JOULES + (HEAD_SEND_JOULES if arrives else 0.0)
    )


def test_record_starts_at_the_first_reading_and_changes_only_on_arrival() -> None:
    nodes = hand_nodes([(9, 50.0, 50.0, 0.9)])
    field = hand_field(3, [QUIET])
    field.truth[1:, 8, 0] = 27.0
    block = run(nodes, field, 3, paper=NEVER_DUE)[0]
    assert not block.delivered.any()
    assert block.record[:, 0].tolist() == [list(QUIET)] * 3


def test_block_size_does_not_change_the_result() -> None:
    whole, parts = small_run(False, 300), small_run(False, 300, block_rounds=7)
    for name in ("sends", "delivered", "record", "spent", "packets_to_bs"):
        assert np.array_equal(joined(whole, name), joined(parts, name))


def test_forwarding_does_not_change_the_sensor_noise() -> None:
    own, always = small_run(False, 50), small_run(True, 50)
    both = joined(own, "delivered") & joined(always, "delivered")
    assert both.any()
    assert np.array_equal(joined(own, "record")[both], joined(always, "record")[both])


def test_a_different_router_rng_leaves_the_readings_unchanged() -> None:
    first = small_run(False, 50, router_rng=np.random.default_rng([3, 4]))
    second = small_run(False, 50, router_rng=np.random.default_rng([4, 4]))
    for name in ("sends", "delivered", "record"):
        assert np.array_equal(joined(first, name), joined(second, name))


def test_run_blocks_runs_with_the_paper_plain_and_hesitant_rules() -> None:
    rules = [
        paper_rule(PAPER),
        plain_rule(PAPER, SETTINGS.sending),
        hesitant_rule(PAPER, SETTINGS.sending),
    ]
    sends = []
    for rule in rules:
        blocks = small_run(True, 300, block_rounds=100, rule=rule)
        assert joined(blocks, "delivered").any()
        sends.append(joined(blocks, "sends"))
        assert len(sends[-1]) == 300
    assert not np.array_equal(sends[0], sends[1])
    assert not np.array_equal(sends[1], sends[2])
