import io
import shutil
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests.test_final_runs import TEMPLATE, read_rows, small_settings
from wsnsim import cli
from wsnsim.settings import Settings

SEED_COUNT = 2
KEYS = ("router", "sending_rule", "forwarding", "scenario", "seed")
FIELDS = ["cell_end", "death_round", "node_type", "sensing_range", "x", "y"]


def run_final(folder: Path, plugin_path: Path) -> tuple[Settings, Path]:
    settings = small_settings(folder, plugin_path, SEED_COUNT)
    tuning = settings.tuning.model_copy(update={"processes": 2})
    settings = settings.model_copy(update={"tuning": tuning})
    config = folder / "config.yaml"
    config.write_text(yaml.safe_dump(settings.model_dump(mode="json")), encoding="utf-8")
    assert not settings.output.results_folder.exists()
    assert cli.main(["--config", str(config), "final"]) == 0
    return settings, config


def node_name(row: dict[str, str]) -> str:
    return f"nodes_{'_'.join(row[key] for key in KEYS)}.npz"


def node_files(settings: Settings) -> dict[str, dict[str, np.ndarray]]:
    found = {}
    for path in (settings.output.results_folder / "final").glob("*.npz"):
        with np.load(path) as saved:
            found[path.name] = {name: saved[name] for name in saved.files}
    return found


def tables(settings: Settings) -> str:
    return (settings.output.reports_folder / "final_tables.md").read_text(encoding="utf-8")


def saved_rows(settings: Settings) -> list[dict[str, str]]:
    return read_rows(settings.output.results_folder / "final" / "runs.csv")


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> tuple[Settings, Path, str]:
    with redirect_stdout(io.StringIO()) as printed:
        settings, config = run_final(tmp_path_factory.mktemp("export"), TEMPLATE)
    return settings, config, printed.getvalue()


def test_final_writes_the_printed_tables_and_one_node_file_per_run(
    exported: tuple[Settings, Path, str],
) -> None:
    settings, _, printed = exported
    assert printed.startswith(tables(settings) + "\nwritten to ")
    rows = saved_rows(settings)
    names = [node_name(row) for row in rows]
    assert len(set(names)) == len(rows) == 36
    assert sorted(node_files(settings)) == sorted(names)
    for forwarding in ("own_trigger", "always"):
        name = f"nodes_regions_paper_{forwarding}_good_{settings.seeds.test.first}.npz"
        assert name in names


def test_node_files_agree_with_their_rows(exported: tuple[Settings, Path, str]) -> None:
    settings = exported[0]
    files = node_files(settings)
    size = settings.network.main_field
    count = sum(settings.paper.nodes_per_region) * size.node_multiplier
    grid = settings.network.coverage_grid
    for row in saved_rows(settings):
        saved = files[node_name(row)]
        assert sorted(saved) == FIELDS
        for name in FIELDS[1:]:
            assert saved[name].shape == (count,)
        assert saved["cell_end"].shape == (grid, grid)
        assert np.all((saved["x"] >= 0) & (saved["x"] <= size.side))
        assert np.all((saved["y"] >= 0) & (saved["y"] <= size.side))
        reach = np.array(settings.network.sensing_range)[saved["node_type"]]
        assert np.array_equal(saved["sensing_range"], reach)
        assert saved["death_round"].min() == int(row["first_dead"])
        assert saved["death_round"].max() == int(row["all_dead"])
        uncovered = round((1 - settings.network.covered_share) * grid * grid)
        assert np.sort(saved["cell_end"], axis=None)[uncovered] == int(row["covered_rounds"])


def test_second_run_from_an_empty_folder_gives_the_same_files(
    exported: tuple[Settings, Path, str],
) -> None:
    settings, config, _ = exported
    first_files, first_tables = node_files(settings), tables(settings)
    shutil.rmtree(settings.output.results_folder)
    assert cli.main(["--config", str(config), "final"]) == 0
    second_files = node_files(settings)
    assert tables(settings) == first_tables
    assert sorted(second_files) == sorted(first_files)
    for name, saved in first_files.items():
        for key, values in saved.items():
            assert np.array_equal(second_files[name][key], values)


def test_missing_plugin_writes_no_node_file_for_its_routers(tmp_path: Path) -> None:
    settings = run_final(tmp_path, tmp_path / "absent.py")[0]
    names = sorted(node_files(settings))
    assert names == sorted(node_name(row) for row in saved_rows(settings))
    assert len(names) == 20
    assert not [name for name in names if name.startswith(("nodes_leach", "nodes_deec"))]
    waiting = tables(settings).split("## Missing rows")[1]
    for router, rule in product(("leach", "deec"), ("every_round", "hesitant")):
        assert f"- {router}, {rule}, always" in waiting
