import shutil
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pytest

from wsnsim.engine import Block, run_blocks
from wsnsim.errors import RouterError
from wsnsim.field import build_field_config, load_field
from wsnsim.metrics import measure_run
from wsnsim.network import Nodes, place_nodes
from wsnsim.routing import (
    direct_router,
    load_router,
    regions_router,
    regions_router_settings,
)
from wsnsim.sending import paper_rule
from wsnsim.settings import FieldSize, Settings, load_settings

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")
PAPER = SETTINGS.paper
SIDE = 100.0
TEMPLATE = ROOT / "wsnsim" / "plugin_template.py"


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


def with_plugin(path: Path) -> Settings:
    engine = SETTINGS.engine.model_copy(update={"plugin_path": path})
    return SETTINGS.model_copy(update={"engine": engine})


FRIEND = with_plugin(ROOT / SETTINGS.engine.plugin_path)


def call_router(
    router: Callable,
    router_settings: np.ndarray,
    nodes: Nodes,
    alive: np.ndarray,
    last_head_round: np.ndarray,
    round_number: int,
    uniform: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    next_hop = np.full(len(alive), 99)
    is_head = np.ones(len(alive), dtype=np.bool_)
    x, y = (np.ascontiguousarray(nodes.positions[:, axis]) for axis in (0, 1))
    router(
        round_number,
        x,
        y,
        nodes.region,
        nodes.type_index,
        nodes.battery,
        nodes.battery.copy(),
        alive,
        last_head_round,
        uniform,
        SIDE,
        router_settings,
        next_hop,
        is_head,
    )
    return next_hop, is_head


def seeded_run(
    settings: Settings, name: str, size: FieldSize, seed: int
) -> tuple[Nodes, np.ndarray, np.ndarray, Iterator[Block]]:
    config = build_field_config(settings.field, PAPER, size, settings.scenarios.good)
    field = load_field(config, seed)
    placement_rng = np.random.default_rng([seed, 1])
    nodes = place_nodes(PAPER, size, placement_rng)
    router, router_settings = load_router(name, settings, size.side)
    blocks = run_blocks(
        PAPER,
        size,
        nodes,
        field,
        paper_rule(PAPER),
        router,
        router_settings,
        True,
        settings.engine.block_rounds,
        placement_rng,
        np.random.default_rng([seed, 3]),
        np.random.default_rng([seed, 4]),
    )
    return nodes, field.truth, field.node_offset, blocks


def covered(run: tuple[str, str, int]) -> int:
    name, size_name, seed = run
    size = getattr(SETTINGS.network, size_name)
    nodes, truth, node_offset, blocks = seeded_run(SETTINGS, name, size, seed)
    measured = measure_run(
        blocks,
        nodes,
        truth,
        node_offset,
        size.side,
        PAPER,
        SETTINGS.network,
        SETTINGS.limits,
    )
    return measured.metrics.covered_rounds


def test_direct_covers_the_match_field_longer_and_the_main_field_shorter() -> None:
    names, sizes = ("regions", "direct"), ("match_field", "main_field")
    seeds = SETTINGS.seeds.test.values()
    runs = list(product(names, sizes, seeds))
    with ProcessPoolExecutor(SETTINGS.tuning.processes) as pool:
        results = list(pool.map(covered, runs))
    means = {
        (name, size): np.mean(
            [result for run, result in zip(runs, results, strict=True) if run[:2] == (name, size)]
        )
        for name, size in product(names, sizes)
    }
    assert means["direct", "match_field"] > means["regions", "match_field"]
    assert means["direct", "main_field"] < means["regions", "main_field"]


def test_direct_sends_every_node_to_the_base_station_without_heads() -> None:
    nodes = place_nodes(PAPER, SETTINGS.network.match_field, np.random.default_rng(1))
    count = len(nodes.region)
    alive = np.arange(count) % 3 != 0
    router, router_settings = load_router("direct", SETTINGS, SIDE)
    assert router is direct_router
    next_hop, is_head = call_router(
        router, router_settings, nodes, alive, np.full(count, -1), 1, np.zeros(count)
    )
    assert next_hop.tolist() == [-1] * count
    assert not is_head.any()


def test_switch_gives_the_regions_router_its_scaled_limits() -> None:
    router, router_settings = load_router("regions", SETTINGS, 200.0)
    assert router is regions_router
    assert np.array_equal(router_settings, regions_router_settings(PAPER, 200.0))


@pytest.mark.parametrize("name", ["leach", "deec"])
def test_copied_template_runs_like_direct(tmp_path: Path, name: str) -> None:
    copy = Path(shutil.copy(TEMPLATE, tmp_path / "routers.py"))
    assert "wsnsim" not in copy.read_text(encoding="utf-8")
    size = SETTINGS.network.match_field.model_copy(update={"max_rounds": 200})
    template = list(seeded_run(with_plugin(copy), name, size, 3)[3])
    direct = list(seeded_run(SETTINGS, "direct", size, 3)[3])
    for field in ("delivered", "spent", "packets_to_bs", "energy"):
        for first, second in zip(template, direct, strict=True):
            assert np.array_equal(getattr(first, field), getattr(second, field))


@pytest.mark.parametrize("name", ["leach", "deec"])
def test_friend_router_gives_valid_routes(name: str) -> None:
    router, router_settings = load_router(name, FRIEND, SIDE)
    assert router_settings.tolist() == [getattr(SETTINGS.routing, f"{name}_head_share")]
    size = SETTINGS.network.match_field.model_copy(update={"max_rounds": 100})
    nodes, _, _, blocks = seeded_run(FRIEND, name, size, 3)
    assert sum(len(block.alive) for block in blocks) == 100
    count = len(nodes.region)
    rng = np.random.default_rng(5)
    alive = rng.random(count) > 0.3
    last_head_round = np.full(count, -1)
    heads_seen = 0
    for number in range(1, 101):
        next_hop, is_head = call_router(
            router, router_settings, nodes, alive, last_head_round, number, rng.random(count)
        )
        assert not is_head[~alive].any()
        assert np.all(next_hop[~alive] == -1)
        assert np.all(next_hop[is_head] == -1)
        targets = next_hop[next_hop != -1]
        assert is_head[targets].all()
        assert alive[targets].all()
        if is_head.any():
            assert np.all(next_hop[alive & ~is_head] != -1)
        last_head_round[is_head] = number
        heads_seen += int(is_head.sum())
    assert heads_seen > 0


@pytest.mark.parametrize("name", ["leach", "deec"])
def test_loading_the_same_plugin_twice_gives_the_same_function(name: str) -> None:
    assert load_router(name, FRIEND, SIDE)[0] is load_router(name, FRIEND, SIDE)[0]


def test_missing_plugin_file_names_the_path_and_the_function(tmp_path: Path) -> None:
    path = tmp_path / "absent.py"
    with pytest.raises(RouterError) as error:
        load_router("leach", with_plugin(path), SIDE)
    assert str(path.resolve()) in str(error.value)
    assert "leach_router" in str(error.value)


def test_missing_plugin_function_names_the_path_and_the_function(tmp_path: Path) -> None:
    path = tmp_path / "routers.py"
    path.write_text("leach_router = None\n", encoding="utf-8")
    with pytest.raises(RouterError) as error:
        load_router("deec", with_plugin(path), SIDE)
    assert str(path.resolve()) in str(error.value)
    assert "deec_router" in str(error.value)


def test_unknown_router_name_is_refused() -> None:
    with pytest.raises(RouterError, match="unknown router 'leech'"):
        load_router("leech", SETTINGS, SIDE)
