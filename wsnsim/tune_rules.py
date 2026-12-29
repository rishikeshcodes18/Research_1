from collections.abc import Mapping, Sequence
from concurrent.futures import Executor
from functools import partial
from typing import Literal

import numpy as np
import optuna
from pydantic import BaseModel, ConfigDict

from wsnsim.experiments import Run, run_all
from wsnsim.results import RunRow
from wsnsim.settings import LimitSettings, Settings, TuningRanges

RuleName = Literal["plain", "hesitant"]

RULES: tuple[RuleName, ...] = ("plain", "hesitant")
EXPERIMENT = "compare_tuning"
SCENARIO = "some_noisy"
MILD_KEYS = ("mild_temperature", "mild_moisture", "mild_humidity")
RULE_KEYS = {
    "plain": ("timer_rounds", "window"),
    "hesitant": ("timer_rounds", "noise_factor", "max_window"),
}
SHARED_KEYS = (*MILD_KEYS, "timer_rounds")
ERROR_NAMES = ("error_temperature", "error_moisture", "error_humidity")
CAUGHT_WEIGHT = 20.0
ERROR_WEIGHTS = (1.0, 0.5, 0.5)


class Tuned(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule: RuleName
    values: dict[str, float]
    score: float
    score_before_exchange: float
    trials: int


def mean_metric(rows: Sequence[RunRow], name: str) -> float:
    return float(np.mean([getattr(row, name) for row in rows]))


def score_rows(rows: Sequence[RunRow], limits: LimitSettings) -> float:
    missing = max(0.0, limits.tuning_caught_share - mean_metric(rows, "caught_share"))
    penalty = CAUGHT_WEIGHT * missing
    for name, weight, limit in zip(
        ERROR_NAMES, ERROR_WEIGHTS, limits.tuning_max_error, strict=True
    ):
        penalty += weight * max(0.0, mean_metric(rows, name) - limit)
    if penalty > 0.0:
        return -penalty
    return mean_metric(rows, "covered_rounds")


def with_rule(settings: Settings, name: RuleName, values: Mapping[str, float]) -> Settings:
    data = {key: values[key] for key in RULE_KEYS[name]}
    data["mild_limits"] = [values[key] for key in MILD_KEYS]
    rule = type(getattr(settings.sending, name)).model_validate(data)
    sending = settings.sending.model_copy(update={name: rule})
    return settings.model_copy(update={"sending": sending})


def tuning_runs(settings: Settings, name: RuleName) -> list[Run]:
    return [
        Run(
            experiment=EXPERIMENT,
            router="regions",
            sending_rule=name,
            forwarding="always",
            scenario=SCENARIO,
            field_size="main_field",
            seed=seed,
        )
        for seed in settings.seeds.tuning.values()
    ]


def evaluate(
    settings: Settings, name: RuleName, values: Mapping[str, float], pool: Executor
) -> float:
    candidate = with_rule(settings, name, values)
    rows = run_all(candidate, tuning_runs(candidate, name), pool)
    return score_rows(rows, settings.limits)


def suggest_values(trial: optuna.Trial, ranges: TuningRanges, name: RuleName) -> dict[str, float]:
    values = {}
    for key in (*MILD_KEYS, *RULE_KEYS[name]):
        low, high = getattr(ranges, key)
        suggest = trial.suggest_int if isinstance(low, int) else trial.suggest_float
        values[key] = suggest(key, low, high)
    return values


def trial_score(settings: Settings, name: RuleName, pool: Executor, trial: optuna.Trial) -> float:
    values = suggest_values(trial, settings.tuning.ranges, name)
    return evaluate(settings, name, values, pool)


def configured_values(settings: Settings, name: RuleName) -> dict[str, float]:
    rule = getattr(settings.sending, name)
    values = dict(zip(MILD_KEYS, rule.mild_limits, strict=True))
    return values | {key: getattr(rule, key) for key in RULE_KEYS[name]}


def shared_part(values: Mapping[str, float]) -> dict[str, float]:
    return {key: values[key] for key in SHARED_KEYS}


def starting_points(settings: Settings, name: RuleName) -> list[dict[str, float]]:
    own = configured_values(settings, name)
    return [own | shared_part(configured_values(settings, source)) for source in RULES]


def exchange_points(
    name: RuleName, own_best: Mapping[str, float], other_best: Mapping[str, float]
) -> list[dict[str, float]]:
    point = dict(own_best) | shared_part(other_best)
    if name == "plain":
        return [point | {"window": 1}, point]
    return [point]


def enqueue(
    study: optuna.Study, ranges: TuningRanges, points: Sequence[Mapping[str, float]]
) -> None:
    for point in points:
        clipped = {}
        for key, value in point.items():
            low, high = getattr(ranges, key)
            clipped[key] = min(max(value, low), high)
        study.enqueue_trial(clipped, skip_if_exists=True)


def search(
    settings: Settings, name: RuleName, pool: Executor, study: optuna.Study, trials: int
) -> None:
    study.optimize(partial(trial_score, settings, name, pool), n_trials=trials)


def new_study(sampler_seed: int) -> optuna.Study:
    sampler = optuna.samplers.TPESampler(multivariate=True, seed=sampler_seed)
    return optuna.create_study(direction="maximize", sampler=sampler)


def run_studies(
    settings: Settings, pool: Executor
) -> tuple[dict[RuleName, optuna.Study], dict[RuleName, float]]:
    tuning = settings.tuning
    studies = {name: new_study(tuning.sampler_seed) for name in RULES}
    for name, study in studies.items():
        enqueue(study, tuning.ranges, starting_points(settings, name))
        search(settings, name, pool, study, tuning.exchange_after)
    before = {name: study.best_value for name, study in studies.items()}
    best = {name: study.best_params for name, study in studies.items()}
    for name, other in zip(RULES, reversed(RULES), strict=True):
        study = studies[name]
        enqueue(study, tuning.ranges, exchange_points(name, best[name], best[other]))
        search(settings, name, pool, study, tuning.compare_trials - tuning.exchange_after)
    return studies, before


def tune_both(settings: Settings, pool: Executor) -> dict[RuleName, Tuned]:
    studies, before = run_studies(settings, pool)
    return {
        name: Tuned(
            rule=name,
            values=study.best_params,
            score=study.best_value,
            score_before_exchange=before[name],
            trials=len(study.trials),
        )
        for name, study in studies.items()
    }
