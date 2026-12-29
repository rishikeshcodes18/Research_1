from pathlib import Path

from wsnsim import compare_rules
from wsnsim.cli import build_parser, compare
from wsnsim.results import RunRow
from wsnsim.settings import Settings, load_settings
from wsnsim.tune_rules import Tuned

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")


def small_settings(folder: Path) -> Settings:
    main = SETTINGS.network.main_field.model_copy(update={"node_multiplier": 1, "max_rounds": 200})
    seeds = {
        name: getattr(SETTINGS.seeds, name).model_copy(update={"count": count})
        for name, count in (("tuning", 2), ("test", 3))
    }
    tuning = {"compare_trials": 4, "exchange_after": 2, "processes": 2}
    output = {"results_folder": folder / "results", "reports_folder": folder / "reports"}
    return SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"main_field": main}),
            "field": SETTINGS.field.model_copy(update={"source": "stand_in"}),
            "seeds": SETTINGS.seeds.model_copy(update=seeds),
            "tuning": SETTINGS.tuning.model_copy(update=tuning),
            "output": SETTINGS.output.model_copy(update=output),
        }
    )


def make_row(rule: str, covered: int, seed: int, caught: float = 1.0) -> RunRow:
    values = dict.fromkeys(("first_dead", "half_dead", "all_dead", "packets_to_bs"), 1)
    values |= dict.fromkeys(("type_first_dead", "type_half_dead", "type_all_dead"), (1, 1, 1))
    values |= dict.fromkeys(("error_temperature", "error_moisture", "error_humidity"), 1.0)
    return RunRow(
        **values,
        events_counted=1,
        events_caught=1,
        covered_rounds=covered,
        caught_share=caught,
        send_rate=0.5,
        experiment="compare",
        router="regions",
        sending_rule=rule,
        forwarding="always",
        scenario="good",
        side=200.0,
        seed=seed,
        capped=False,
    )


def test_every_protocol_runs_on_every_test_seed_in_all_scenarios() -> None:
    runs = compare_rules.compare_runs(SETTINGS)
    assert len(runs) == 4 * 3 * SETTINGS.seeds.test.count
    assert {(run.sending_rule, run.forwarding) for run in runs} == set(compare_rules.PROTOCOLS)
    assert ("paper", "own_trigger") in compare_rules.PROTOCOLS
    assert {run.seed for run in runs} == set(SETTINGS.seeds.test.values())
    assert {run.field_size for run in runs} == {"main_field"}


def test_equal_covered_rounds_give_no_test() -> None:
    plain = [make_row("plain", 100, seed) for seed in (1, 2)]
    hesitant = [make_row("hesitant", 100, seed) for seed in (1, 2)]
    assert compare_rules.signed_rank(plain, hesitant) == "no test, all differences are zero"


def test_the_comparison_reports_a_loss_as_a_loss() -> None:
    rows = [make_row("plain", 200 + seed, seed) for seed in range(6)]
    rows += [make_row("hesitant", 100, seed) for seed in range(6)]
    line = compare_rules.comparison_row(SETTINGS, "good", rows)
    assert "-102" in line
    assert "| 0 / 6 / 0 |" in line
    assert "p = 0.03125" in line


def test_broken_real_limits_are_named() -> None:
    rows = [make_row("plain", 100, 1, caught=0.9)]
    assert compare_rules.broken_limits(SETTINGS, rows) == ["caught_share"]


def test_the_headline_table_names_the_broken_limit_of_each_rule() -> None:
    rows = [make_row("plain", 100, seed) for seed in (1, 2)]
    rows += [make_row("hesitant", 100, seed, caught=0.9) for seed in (1, 2)]
    line = compare_rules.comparison_row(SETTINGS, "good", rows)
    assert line.endswith("| plain yes; hesitant no: caught_share |")


def test_compare_writes_the_report_and_every_run(tmp_path: Path) -> None:
    settings = small_settings(tmp_path)
    path, report = compare_rules.write_comparison(settings)
    assert path.read_text(encoding="utf-8") == report
    for scenario in compare_rules.SCENARIOS:
        assert f"## Scenario {scenario}" in report
    for name in compare_rules.METRIC_FORMATS:
        assert f"| {name} |" in report
    assert "| trials | 4 | 4 |" in report
    assert "| best score before exchange |" in report
    assert "| Wilcoxon | Holds real limits |" in report
    assert "After 2 trials" in report
    runs = (tmp_path / "results" / "compare" / "runs.csv").read_text(encoding="utf-8")
    assert len(runs.splitlines()) == 1 + 4 * 3 * 3


def test_the_command_line_has_compare() -> None:
    assert build_parser().parse_args(["compare"]).run is compare


def test_tuned_winners_are_used_in_the_test_runs(tmp_path: Path, monkeypatch) -> None:
    values = {"mild_temperature": 2.0, "mild_moisture": 4.0, "mild_humidity": 5.0}
    values |= {"timer_rounds": 9, "window": 2, "noise_factor": 1.0, "max_window": 3}
    monkeypatch.setattr(
        compare_rules,
        "tune_both",
        lambda settings, pool: {
            name: Tuned(rule=name, values=values, score=1.0, score_before_exchange=1.0, trials=1)
            for name in compare_rules.RULES
        },
    )
    used = []
    monkeypatch.setattr(
        compare_rules, "run_all", lambda settings, runs, pool: used.append(settings.sending) or []
    )
    compare_rules.run_comparison(small_settings(tmp_path), None)
    assert used[0].plain.timer_rounds == used[0].hesitant.timer_rounds == 9
