from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from wsnsim import cli
from wsnsim.match_baseline import (
    Tuned,
    find_deviations,
    is_match,
    match_loss,
    median_results,
    run_seeds,
    tune_field,
    write_baseline_report,
)
from wsnsim.settings import SeedRange, Settings, load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")


def small_settings(tmp_path: Path) -> Settings:
    match_field = SETTINGS.network.match_field.model_copy(update={"max_rounds": 200})
    seeds = SETTINGS.seeds.model_copy(
        update={"match": SeedRange(first=1, count=2), "check": SeedRange(first=2001, count=3)}
    )
    return SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"match_field": match_field}),
            "seeds": seeds,
            "match_baseline": SETTINGS.match_baseline.model_copy(update={"trials": 1}),
            "tuning": SETTINGS.tuning.model_copy(update={"processes": 2}),
            "output": SETTINGS.output.model_copy(
                update={"results_folder": tmp_path / "results", "reports_folder": tmp_path}
            ),
        }
    )


def test_deviations_and_loss_match_a_hand_count() -> None:
    deviations = find_deviations({"early": 90.0, "late": 230.0}, {"early": 100, "late": 200})
    assert deviations == pytest.approx({"early": 0.10, "late": 0.15})
    assert match_loss(deviations) == pytest.approx(0.15 + 0.1 * 0.25)


def test_exactly_ten_percent_off_is_a_match_and_more_is_not() -> None:
    reported = {"packets_to_bs": 63090}
    assert is_match(find_deviations({"packets_to_bs": 69399.0}, reported), 0.10)
    assert not is_match(find_deviations({"packets_to_bs": 69400.0}, reported), 0.10)


def test_first_trial_uses_the_values_in_the_config(tmp_path: Path) -> None:
    settings = small_settings(tmp_path)
    tuned = tune_field(settings)
    assert tuned.trials == 1
    assert tuned.values == {
        name: getattr(settings.field, name) for name, _ in settings.match_baseline.ranges
    }


def test_report_shows_paper_match_and_check_numbers(tmp_path: Path) -> None:
    path, report = write_baseline_report(small_settings(tmp_path))
    assert path == tmp_path / "baseline.md"
    assert path.read_text(encoding="utf-8") == report
    assert "| first_dead | 1408 | 200 | 85.8% | 200 | 85.8% | 200 to 200 |" in report
    assert "FAIL" in report
    saved = tmp_path / "results" / "baseline" / "runs.csv"
    assert len(saved.read_text(encoding="utf-8").splitlines()) == 1 + 2 + 3


def test_medians_over_the_match_seeds_are_within_tolerance_of_the_paper() -> None:
    with ProcessPoolExecutor(SETTINGS.tuning.processes) as pool:
        rows = run_seeds(SETTINGS, SETTINGS.seeds.match, pool)
    assert len(rows) == 20
    medians = median_results(SETTINGS, rows)
    deviations = find_deviations(medians, SETTINGS.paper.reported.model_dump())
    assert is_match(deviations, 0.10), (medians, deviations)


@pytest.mark.parametrize(("deviation", "exit_code"), [(0.11, 1), (0.09, 0)])
def test_tune_command_exit_code_follows_the_result(
    monkeypatch: pytest.MonkeyPatch, deviation: float, exit_code: int
) -> None:
    tuned = Tuned(
        values={}, medians={"first_dead": 1.0}, deviations={"first_dead": deviation}, trials=1
    )
    monkeypatch.setattr(cli, "tune_field", lambda settings: tuned)
    arguments = ["--config", str(Path(__file__).parents[1] / "config.yaml"), "baseline", "--tune"]
    try:
        code = cli.main(arguments)
    except SystemExit as stopped:
        code = stopped.code
    assert code == exit_code
