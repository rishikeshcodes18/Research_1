from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError

from wsnsim import tune_rules
from wsnsim.results import RunRow
from wsnsim.settings import Settings, load_settings

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")


def small_settings() -> Settings:
    main = SETTINGS.network.main_field.model_copy(update={"node_multiplier": 1, "max_rounds": 200})
    tuning_seeds = SETTINGS.seeds.tuning.model_copy(update={"count": 2})
    return SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"main_field": main}),
            "field": SETTINGS.field.model_copy(update={"source": "stand_in"}),
            "seeds": SETTINGS.seeds.model_copy(update={"tuning": tuning_seeds}),
            "tuning": SETTINGS.tuning.model_copy(update={"compare_trials": 6, "exchange_after": 3}),
        }
    )


def make_row(**changes: object) -> RunRow:
    values = dict.fromkeys(("first_dead", "half_dead", "all_dead", "packets_to_bs"), 1)
    values |= dict.fromkeys(("type_first_dead", "type_half_dead", "type_all_dead"), (1, 1, 1))
    values |= {
        "events_counted": 1,
        "events_caught": 1,
        "covered_rounds": 1000,
        "caught_share": 1.0,
        "error_temperature": 1.0,
        "error_moisture": 1.0,
        "error_humidity": 1.0,
        "send_rate": 0.5,
        "experiment": "trial",
        "router": "regions",
        "sending_rule": "plain",
        "forwarding": "always",
        "scenario": "some_noisy",
        "side": 200.0,
        "seed": 101,
        "capped": False,
    }
    return RunRow(**values | changes)


def test_score_is_mean_covered_rounds_when_the_mean_metrics_hold_the_limits() -> None:
    rows = [
        make_row(covered_rounds=1000, caught_share=0.93, error_temperature=2.5),
        make_row(covered_rounds=2000, caught_share=1.0, error_temperature=1.0, all_dead=9),
    ]
    assert tune_rules.score_rows(rows, SETTINGS.limits) == 1500


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"caught_share": 0.86}, -2.0),
        ({"error_temperature": 2.9}, -1.0),
        ({"error_moisture": 6.75}, -1.0),
        ({"error_humidity": 6.75}, -1.0),
        ({"caught_share": 0.9599999}, -2e-6),
    ],
)
def test_a_broken_tuning_limit_scores_below_zero(changes: dict, expected: float) -> None:
    score = tune_rules.score_rows([make_row(**changes)], SETTINGS.limits)
    assert score == pytest.approx(expected)
    assert score < 0


def test_a_candidate_replaces_only_its_own_rule() -> None:
    values = {
        "mild_temperature": 2.0,
        "mild_moisture": 4.0,
        "mild_humidity": 5.0,
        "timer_rounds": 7,
        "window": 3,
    }
    candidate = tune_rules.with_rule(SETTINGS, "plain", values)
    assert candidate.sending.plain.mild_limits == (2.0, 4.0, 5.0)
    assert candidate.sending.plain.timer_rounds == 7
    assert candidate.sending.plain.window == 3
    assert candidate.sending.hesitant == SETTINGS.sending.hesitant
    assert candidate.paper == SETTINGS.paper


def fake_evaluate(
    settings: Settings, name: str, values: Mapping[str, float], pool: object
) -> float:
    target = 2.0 if name == "plain" else 7.0
    return -abs(values["mild_temperature"] - target)


def search_settings(trials: int = 14, exchange_after: int = 12) -> Settings:
    tuning = SETTINGS.tuning.model_copy(
        update={"compare_trials": trials, "exchange_after": exchange_after}
    )
    return SETTINGS.model_copy(update={"tuning": tuning})


def shared(params: Mapping[str, float]) -> dict[str, float]:
    return {key: params[key] for key in tune_rules.SHARED_KEYS}


def test_both_rules_evaluate_the_same_shared_starts(monkeypatch) -> None:
    monkeypatch.setattr(tune_rules, "evaluate", fake_evaluate)
    studies, _ = tune_rules.run_studies(search_settings(), None)
    plain, hesitant = (studies[name].trials for name in tune_rules.RULES)
    for index, source in enumerate((SETTINGS.sending.plain, SETTINGS.sending.hesitant)):
        expected = dict(zip(tune_rules.MILD_KEYS, source.mild_limits, strict=True))
        expected["timer_rounds"] = source.timer_rounds
        assert shared(plain[index].params) == shared(hesitant[index].params) == expected
        assert plain[index].value is not None and hesitant[index].value is not None
        assert plain[index].params["window"] == SETTINGS.sending.plain.window
        assert hesitant[index].params["noise_factor"] == SETTINGS.sending.hesitant.noise_factor
        assert hesitant[index].params["max_window"] == SETTINGS.sending.hesitant.max_window


def test_the_exchange_passes_the_other_rules_best_limits(monkeypatch) -> None:
    monkeypatch.setattr(tune_rules, "evaluate", fake_evaluate)
    studies, before = tune_rules.run_studies(search_settings(), None)
    plain, hesitant = (studies[name].trials for name in tune_rules.RULES)
    for trials in (plain, hesitant):
        assert len(trials) == 14
        assert all(trial.state.is_finished() for trial in trials)
    plain_best = max(plain[:12], key=lambda trial: trial.value)
    hesitant_best = max(hesitant[:12], key=lambda trial: trial.value)
    assert shared(plain_best.params) != shared(hesitant_best.params)
    assert before == {"plain": plain_best.value, "hesitant": hesitant_best.value}
    assert plain[12].params == plain_best.params | shared(hesitant_best.params) | {"window": 1}
    if plain_best.params["window"] != 1:
        assert plain[13].params == plain_best.params | shared(hesitant_best.params)
    assert hesitant[12].params == hesitant_best.params | shared(plain_best.params)


def test_a_point_already_tried_is_skipped_and_values_are_clipped(monkeypatch) -> None:
    study = tune_rules.new_study(1)
    point = tune_rules.configured_values(SETTINGS, "plain") | {"window": 99}
    ranges = SETTINGS.tuning.ranges
    tune_rules.enqueue(study, ranges, [point, point, point | {"window": ranges.window[1]}])
    assert len(study.trials) == 1
    monkeypatch.setattr(tune_rules, "evaluate", fake_evaluate)
    tune_rules.search(SETTINGS, "plain", None, study, 1)
    assert study.trials[0].params["window"] == ranges.window[1]


def test_both_rules_get_the_same_trials_seeds_and_repeatable_winners() -> None:
    settings = small_settings()
    with ProcessPoolExecutor(2) as pool:
        winners = tune_rules.tune_both(settings, pool)
        again = tune_rules.tune_both(settings, pool)
    assert [winners[name].trials for name in tune_rules.RULES] == [6, 6]
    assert winners == again
    for winner in winners.values():
        assert winner.score >= winner.score_before_exchange
        for key, value in winner.values.items():
            low, high = getattr(settings.tuning.ranges, key)
            assert low <= value <= high
    seeds = [
        [run.seed for run in tune_rules.tuning_runs(settings, name)] for name in tune_rules.RULES
    ]
    assert seeds[0] == seeds[1] == list(settings.seeds.tuning.values())


def test_the_exchange_must_come_before_the_last_trial() -> None:
    data = SETTINGS.tuning.model_dump() | {"exchange_after": SETTINGS.tuning.compare_trials}
    with pytest.raises(ValidationError, match="exchange_after"):
        type(SETTINGS.tuning).model_validate(data)
