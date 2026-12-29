from collections.abc import Iterator
from pathlib import Path

import pytest

from wsnsim import cli, match_baseline, menu
from wsnsim.routing import ROUTER_NAMES
from wsnsim.settings import SeedRange, Settings, load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")


def small_settings(max_rounds: int = 200) -> Settings:
    match_field = SETTINGS.network.match_field.model_copy(update={"max_rounds": max_rounds})
    seeds = SETTINGS.seeds.model_copy(update={"test": SeedRange(first=1001, count=2)})
    return SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"match_field": match_field}),
            "seeds": seeds,
            "tuning": SETTINGS.tuning.model_copy(update={"processes": 2}),
        }
    )


def run_cli(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> int:
    remaining: Iterator[str] = iter(answers)

    def fake_input(prompt: str) -> str:
        answer = next(remaining, None)
        if answer is None:
            raise EOFError
        return answer

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(cli, "load_settings", lambda path: small_settings())
    return cli.main(["menu"])


def table_names(output: str) -> list[str]:
    return [line.split()[0] for line in output.splitlines() if line.startswith(ROUTER_NAMES)]


def test_run_all_prints_one_table_with_four_rows_in_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(monkeypatch, ["5", "0"]) == 0
    output = capsys.readouterr().out
    assert output.count("Algorithm") == 1
    assert table_names(output) == list(ROUTER_NAMES)
    assert [f"running {name}..." in output for name in ROUTER_NAMES] == [True] * 4
    forwarding = [line.split()[1] for line in output.splitlines() if line.startswith(ROUTER_NAMES)]
    assert forwarding == ["own_trigger", "always", "always", "always"]


@pytest.mark.parametrize(("choice", "name"), list(zip("1234", ROUTER_NAMES, strict=True)))
def test_a_single_choice_runs_only_its_algorithm(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], choice: str, name: str
) -> None:
    assert run_cli(monkeypatch, [choice, "0"]) == 0
    assert table_names(capsys.readouterr().out) == [name]


def test_an_invalid_choice_asks_again_and_end_of_input_exits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(monkeypatch, ["9", "abc"]) == 0
    output = capsys.readouterr().out
    assert output.count("invalid choice") == 2
    assert output.count("0 Exit") == 3


def test_zero_exits_without_running(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(monkeypatch, ["0", "5"]) == 0
    assert "Algorithm" not in capsys.readouterr().out


def test_a_missing_plugin_is_a_readable_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    settings = small_settings()
    engine = settings.engine.model_copy(update={"plugin_path": tmp_path / "missing.py"})
    broken = settings.model_copy(update={"engine": engine})
    monkeypatch.setattr("builtins.input", lambda prompt: "3")
    monkeypatch.setattr(cli, "load_settings", lambda path: broken)
    assert cli.main(["menu"]) == 1
    assert "plug-in file not found" in capsys.readouterr().err


def test_regions_row_equals_the_baseline_run() -> None:
    settings = small_settings()
    row = menu.run_seed(settings, settings.network.match_field, "regions", 1001)
    baseline = match_baseline.run_seed(settings, 1001)
    assert row.model_dump(exclude={"experiment"}) == baseline.model_dump(exclude={"experiment"})


def test_a_capped_run_marks_all_dead() -> None:
    settings = small_settings(max_rounds=50)
    capped = menu.run_seed(settings, settings.network.match_field, "direct", 1001)
    finished = capped.model_copy(update={"capped": False})
    assert capped.capped
    assert ">=50.0" in menu.build_table([[finished, capped]])
    assert ">=" not in menu.build_table([[finished]])
