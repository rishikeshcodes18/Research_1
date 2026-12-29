import csv
from collections import Counter
from itertools import product
from pathlib import Path

import pytest

from wsnsim import cli
from wsnsim.final_runs import TABLE_ROWS, write_final
from wsnsim.settings import Settings, load_settings

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")
TEMPLATE = ROOT / "wsnsim" / "plugin_template.py"
SCENARIOS = ("some_noisy", "good")


def small_settings(folder: Path, plugin_path: Path, seed_count: int) -> Settings:
    main_field = SETTINGS.network.main_field.model_copy(
        update={"node_multiplier": 1, "max_rounds": 50}
    )
    test_seeds = SETTINGS.seeds.test.model_copy(update={"count": seed_count})
    output = {"results_folder": folder / "results", "reports_folder": folder / "reports"}
    return SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"main_field": main_field}),
            "field": SETTINGS.field.model_copy(update={"source": "stand_in"}),
            "engine": SETTINGS.engine.model_copy(update={"plugin_path": plugin_path}),
            "seeds": SETTINGS.seeds.model_copy(update={"test": test_seeds}),
            "output": SETTINGS.output.model_copy(update=output),
        }
    )


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def row_counts(rows: list[dict[str, str]]) -> Counter:
    keys = ("router", "sending_rule", "forwarding", "scenario")
    return Counter(tuple(row[key] for key in keys) for row in rows)


def expected_counts(table_rows: list[tuple[str, str, str]], seed_count: int) -> dict:
    return {(*row, scenario): seed_count for row, scenario in product(table_rows, SCENARIOS)}


@pytest.fixture(scope="module")
def full_run(tmp_path_factory: pytest.TempPathFactory) -> tuple[Settings, Path, str]:
    settings = small_settings(tmp_path_factory.mktemp("full"), TEMPLATE, 20)
    path, summary = write_final(settings)
    return settings, path, summary


def test_every_row_has_every_test_seed_in_both_scenarios(
    full_run: tuple[Settings, Path, str],
) -> None:
    settings, path, summary = full_run
    rows = read_rows(path)
    assert path == settings.output.results_folder / "final" / "runs.csv"
    assert len(rows) == 360
    assert row_counts(rows) == expected_counts(list(TABLE_ROWS), 20)
    assert len({tuple(row.values())[:7] for row in rows}) == 360
    assert {int(row["seed"]) for row in rows} == set(SETTINGS.seeds.test.values())
    assert {float(row["side"]) for row in rows} == {SETTINGS.network.main_field.side}
    assert {row["experiment"] for row in rows} == {"final"}
    assert "## Missing rows" not in summary
    assert not settings.output.reports_folder.exists()


def test_every_round_sends_every_round(full_run: tuple[Settings, Path, str]) -> None:
    rows = read_rows(full_run[1])
    every = {float(row["send_rate"]) for row in rows if row["sending_rule"] == "every_round"}
    assert every == {1.0}
    assert all(float(row["send_rate"]) < 1.0 for row in rows if row["sending_rule"] == "paper")


def test_the_two_paper_rows_stay_separate(full_run: tuple[Settings, Path, str]) -> None:
    summary = full_run[2]
    for forwarding in ("own_trigger", "always"):
        start = f"| regions | paper | {forwarding} | 20 | "
        assert sum(line.startswith(start) for line in summary.splitlines()) == 2
    assert f"timer_rounds {SETTINGS.sending.hesitant.timer_rounds}" in summary
    assert "mean over the test seeds" in summary


def test_missing_plugin_file_leaves_four_rows_waiting(tmp_path: Path) -> None:
    settings = small_settings(tmp_path, tmp_path / "absent.py", 2)
    path, summary = write_final(settings)
    ran = [row for row in TABLE_ROWS if row[0] in ("regions", "direct")]
    assert len(ran) == 5
    assert row_counts(read_rows(path)) == expected_counts(ran, 2)
    waiting = summary.split("## Missing rows")[1]
    for router, rule in product(("leach", "deec"), ("every_round", "hesitant")):
        assert f"- {router}, {rule}, always" in waiting


def test_only_the_missing_router_waits(tmp_path: Path) -> None:
    plugin = tmp_path / "only_leach.py"
    source = TEMPLATE.read_text(encoding="utf-8").replace("def deec_router(", "def unused(")
    plugin.write_text(source + "\n\ndeec_router = None\n", encoding="utf-8")
    path, summary = write_final(small_settings(tmp_path, plugin, 2))
    ran = [row for row in TABLE_ROWS if row[0] != "deec"]
    assert row_counts(read_rows(path)) == expected_counts(ran, 2)
    waiting = summary.split("## Missing rows")[1]
    assert [line for line in waiting.splitlines() if line.startswith("- ")] == [
        "- deec, every_round, always",
        "- deec, hesitant, always",
    ]


def test_cli_final_prints_the_summary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = (Path("tables.md"), Path("out") / "runs.csv")
    monkeypatch.setattr(cli, "write_export", lambda settings: (*paths, "the summary"))
    assert cli.main(["--config", str(ROOT / "config.yaml"), "final"]) == 0
    assert capsys.readouterr().out == (
        f"the summary\nwritten to {paths[0]}\nwritten to {paths[1]}\n"
        f"node files written to {paths[1].parent}\n"
    )
