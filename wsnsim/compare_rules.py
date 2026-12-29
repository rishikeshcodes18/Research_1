from collections.abc import Mapping, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

from wsnsim.experiments import Run, run_all
from wsnsim.results import RunRow, write_runs
from wsnsim.settings import Scenarios, Settings
from wsnsim.tune_rules import (
    ERROR_NAMES,
    RULES,
    SCENARIO,
    Tuned,
    mean_metric,
    tune_both,
    with_rule,
)

EXPERIMENT = "compare"
PROTOCOLS = (("paper", "own_trigger"), ("plain", "always"), ("hesitant", "always"))
SCENARIOS = tuple(Scenarios.model_fields)
METRIC_FORMATS = {
    "covered_rounds": ".0f",
    "first_dead": ".0f",
    "caught_share": ".4f",
    "error_temperature": ".2f",
    "error_moisture": ".2f",
    "error_humidity": ".2f",
    "send_rate": ".4f",
}

Winners = Mapping[str, Tuned]


def compare_runs(settings: Settings) -> list[Run]:
    return [
        Run(
            experiment=EXPERIMENT,
            router="regions",
            sending_rule=rule,
            forwarding=forwarding,
            scenario=scenario,
            field_size="main_field",
            seed=seed,
        )
        for scenario in SCENARIOS
        for rule, forwarding in PROTOCOLS
        for seed in settings.seeds.test.values()
    ]


def run_comparison(settings: Settings, pool: Executor) -> tuple[Winners, list[RunRow]]:
    winners = tune_both(settings, pool)
    tuned = settings
    for name, winner in winners.items():
        tuned = with_rule(tuned, name, winner.values)
    return winners, run_all(tuned, compare_runs(tuned), pool)


def select(rows: Sequence[RunRow], scenario: str, rule: str) -> list[RunRow]:
    return [row for row in rows if row.scenario == scenario and row.sending_rule == rule]


def broken_limits(settings: Settings, rows: Sequence[RunRow]) -> list[str]:
    limits = settings.limits
    broken = []
    if mean_metric(rows, "caught_share") < limits.caught_share:
        broken.append("caught_share")
    for name, limit in zip(ERROR_NAMES, limits.max_error, strict=True):
        if mean_metric(rows, name) > limit:
            broken.append(name)
    return broken


def limit_verdict(settings: Settings, rows: Sequence[RunRow]) -> str:
    broken = broken_limits(settings, rows)
    return f"no: {', '.join(broken)}" if broken else "yes"


def mean_and_deviation(rows: Sequence[RunRow], name: str) -> str:
    values = [getattr(row, name) for row in rows]
    deviation = np.std(values, ddof=1) if len(values) > 1 else 0.0
    style = METRIC_FORMATS[name]
    return f"{np.mean(values):{style}} ± {deviation:{style}}"


def signed_rank(plain: Sequence[RunRow], hesitant: Sequence[RunRow]) -> str:
    difference = np.array(
        [h.covered_rounds - p.covered_rounds for p, h in zip(plain, hesitant, strict=True)]
    )
    if not np.any(difference):
        return "no test, all differences are zero"
    return f"p = {wilcoxon(difference).pvalue:.4g}"


def comparison_row(settings: Settings, scenario: str, rows: Sequence[RunRow]) -> str:
    plain, hesitant = (select(rows, scenario, rule) for rule in RULES)
    pairs = list(zip(plain, hesitant, strict=True))
    higher = sum(h.covered_rounds > p.covered_rounds for p, h in pairs)
    lower = sum(h.covered_rounds < p.covered_rounds for p, h in pairs)
    base = mean_metric(plain, "covered_rounds")
    change = mean_metric(hesitant, "covered_rounds") - base
    share = f" ({change / base:+.1%})" if base else ""
    return (
        f"| {scenario} | {base:.0f} | {base + change:.0f} | {change:+.0f}{share} "
        f"| {higher} / {lower} / {len(pairs) - higher - lower} | {signed_rank(plain, hesitant)} "
        f"| plain {limit_verdict(settings, plain)}; "
        f"hesitant {limit_verdict(settings, hesitant)} |"
    )


def comparison_table(settings: Settings, rows: Sequence[RunRow]) -> list[str]:
    return [
        "## Plain against hesitant, covered_rounds",
        "",
        "Wilcoxon signed-rank test, two sided, paired by seed. Change is hesitant minus plain. "
        "Seeds lists how often hesitant was higher, lower and equal. "
        "The last column says whether each rule holds the real limits.",
        "",
        "| Scenario | Plain mean | Hesitant mean | Change | Seeds | Wilcoxon | Holds real limits |",
        "|---|---|---|---|---|---|---|",
        *(comparison_row(settings, scenario, rows) for scenario in SCENARIOS),
    ]


def winner_table(winners: Winners) -> list[str]:
    plain, hesitant = (winners[name] for name in RULES)
    keys = dict.fromkeys([*plain.values, *hesitant.values])
    lines = [
        "## Winning settings",
        "",
        "| Setting | Plain | Hesitant |",
        "|---|---|---|",
        f"| trials | {plain.trials} | {hesitant.trials} |",
        f"| best score before exchange | {plain.score_before_exchange:.6g} "
        f"| {hesitant.score_before_exchange:.6g} |",
        f"| best tuning score | {plain.score:.6g} | {hesitant.score:.6g} |",
        f"| holds tuning limits | {'no' if plain.score < 0 else 'yes'} "
        f"| {'no' if hesitant.score < 0 else 'yes'} |",
    ]
    for key in keys:
        cells = [
            f"{winner.values[key]:.4g}" if key in winner.values else "-"
            for winner in (plain, hesitant)
        ]
        lines.append(f"| {key} | {cells[0]} | {cells[1]} |")
    return lines


def scenario_table(settings: Settings, scenario: str, rows: Sequence[RunRow]) -> list[str]:
    groups = [select(rows, scenario, rule) for rule, _ in PROTOCOLS]
    lines = [
        f"## Scenario {scenario}",
        "",
        "| Metric | Paper's protocol | Plain | Hesitant |",
        "|---|---|---|---|",
    ]
    for name in METRIC_FORMATS:
        cells = " | ".join(mean_and_deviation(group, name) for group in groups)
        lines.append(f"| {name} | {cells} |")
    verdicts = " | ".join(limit_verdict(settings, group) for group in groups)
    lines.append(f"| holds real limits | {verdicts} |")
    capped = " | ".join(f"{sum(row.capped for row in group)} of {len(group)}" for group in groups)
    lines.append(f"| capped runs | {capped} |")
    return lines


def build_report(settings: Settings, winners: Winners, rows: Sequence[RunRow]) -> str:
    limits, seeds = settings.limits, settings.seeds
    errors = ", ".join(f"{limit:g}" for limit in limits.max_error)
    lines = [
        "# Hesitation check",
        "",
        f"Main field, regions router. Weather source: {settings.field.source}. Both rules were "
        f"tuned on {seeds.tuning.count} tuning seeds in scenario {SCENARIO} with sampler seed "
        f"{settings.tuning.sampler_seed}, then run on {seeds.test.count} test seeds. "
        f"Each rule had {settings.tuning.compare_trials} trials, the enqueued points included. "
        "Both searches started from the mild limits and timer of the plain and of the hesitant "
        "rule in config.yaml, each with its own window settings from there. After "
        f"{settings.tuning.exchange_after} trials each search was also given the other rule's "
        "best mild limits and timer so far: plain with window 1 and with its own best window, "
        "hesitant with its own best noise_factor and max_window. A point already tried was not "
        "repeated. "
        "Plain and hesitant forward everything they receive. The paper's protocol uses the "
        "paper's rule and forwards only when the cluster head's own reading triggers.",
        "",
        f"Real limits, checked on the mean over the test seeds: caught_share at least "
        f"{limits.caught_share:g}, errors (temperature, moisture, humidity) at most {errors}. "
        "Table cells are mean ± standard deviation. A capped run reached the last round with "
        "nodes alive, so its lifetime numbers can be too low.",
        "",
        *comparison_table(settings, rows),
        "",
        *winner_table(winners),
    ]
    for scenario in SCENARIOS:
        lines += ["", *scenario_table(settings, scenario, rows)]
    return "\n".join(lines) + "\n"


def write_comparison(settings: Settings) -> tuple[Path, str]:
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        winners, rows = run_comparison(settings, pool)
    write_runs(settings.output.results_folder, EXPERIMENT, rows)
    report = build_report(settings, winners, rows)
    path = settings.output.reports_folder / "hesitation_check.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path, report
