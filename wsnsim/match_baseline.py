from collections.abc import Mapping, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import optuna
from pydantic import BaseModel, ConfigDict

from wsnsim.engine import run_blocks
from wsnsim.field import build_field_config, load_field
from wsnsim.metrics import measure_run
from wsnsim.network import place_nodes
from wsnsim.results import RunRow, write_runs
from wsnsim.routing import regions_router, regions_router_settings
from wsnsim.sending import paper_rule
from wsnsim.settings import SeedRange, Settings

EXPERIMENT = "baseline"
SCENARIO = "good"
PLACEMENT_STREAM, NOISE_STREAM, ROUTER_STREAM = 1, 3, 4


class Tuned(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    values: dict[str, float]
    medians: dict[str, float]
    deviations: dict[str, float]
    trials: int


def run_seed(settings: Settings, seed: int) -> RunRow:
    paper, size = settings.paper, settings.network.match_field
    scenario = getattr(settings.scenarios, SCENARIO)
    field = load_field(build_field_config(settings.field, paper, size, scenario), seed)
    placement_rng = np.random.default_rng([seed, PLACEMENT_STREAM])
    nodes = place_nodes(paper, size, placement_rng)
    blocks = run_blocks(
        paper,
        size,
        nodes,
        field,
        paper_rule(paper),
        regions_router,
        regions_router_settings(paper, size.side),
        False,
        settings.engine.block_rounds,
        placement_rng,
        np.random.default_rng([seed, NOISE_STREAM]),
        np.random.default_rng([seed, ROUTER_STREAM]),
    )
    measured = measure_run(
        blocks,
        nodes,
        field.truth,
        field.node_offset,
        size.side,
        paper,
        settings.network,
        settings.limits,
    )
    return RunRow(
        experiment=EXPERIMENT,
        router="regions",
        sending_rule="paper",
        forwarding="own_trigger",
        scenario=SCENARIO,
        side=size.side,
        seed=seed,
        capped=measured.capped,
        **measured.metrics.model_dump(),
    )


def run_seeds(settings: Settings, seeds: SeedRange, pool: Executor) -> list[RunRow]:
    return list(pool.map(partial(run_seed, settings), seeds.values()))


def median_results(settings: Settings, rows: Sequence[RunRow]) -> dict[str, float]:
    names = type(settings.paper.reported).model_fields
    return {name: float(np.median([getattr(row, name) for row in rows])) for name in names}


def find_deviations(
    medians: Mapping[str, float], reported: Mapping[str, float]
) -> dict[str, float]:
    return {name: abs(medians[name] - paper) / paper for name, paper in reported.items()}


def match_loss(deviations: Mapping[str, float]) -> float:
    return max(deviations.values()) + 0.1 * sum(deviations.values())


def is_match(deviations: Mapping[str, float], tolerance: float) -> bool:
    return all(deviation <= tolerance for deviation in deviations.values())


def with_field_values(settings: Settings, values: Mapping[str, float]) -> Settings:
    return settings.model_copy(update={"field": settings.field.model_copy(update=dict(values))})


def trial_loss(settings: Settings, pool: Executor, trial: optuna.Trial) -> float:
    values = {
        name: trial.suggest_float(name, *bounds) for name, bounds in settings.match_baseline.ranges
    }
    rows = run_seeds(with_field_values(settings, values), settings.seeds.match, pool)
    medians = median_results(settings, rows)
    deviations = find_deviations(medians, settings.paper.reported.model_dump())
    trial.set_user_attr("medians", medians)
    trial.set_user_attr("deviations", deviations)
    return match_loss(deviations)


def tune_field(settings: Settings) -> Tuned:
    matching = settings.match_baseline
    sampler = optuna.samplers.TPESampler(multivariate=True, seed=matching.sampler_seed)
    study = optuna.create_study(sampler=sampler)
    study.enqueue_trial({name: getattr(settings.field, name) for name, _ in matching.ranges})
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        study.optimize(partial(trial_loss, settings, pool), n_trials=matching.trials)
    return Tuned(
        values=study.best_params,
        trials=len(study.trials),
        **study.best_trial.user_attrs,
    )


def build_report(
    settings: Settings, match_rows: Sequence[RunRow], check_rows: Sequence[RunRow]
) -> str:
    reported = settings.paper.reported.model_dump()
    match, check = (median_results(settings, rows) for rows in (match_rows, check_rows))
    match_off, check_off = (find_deviations(medians, reported) for medians in (match, check))
    tolerance = settings.match_baseline.tolerance
    verdict = "PASS" if is_match(match_off, tolerance) else "FAIL"
    lines = [
        "# Baseline match",
        "",
        f"{verdict}: all four medians on the {len(match_rows)} match seeds must be within "
        f"{tolerance:.0%} of the paper. The {len(check_rows)} check seeds were not used to "
        "choose any value.",
        "",
        f"Weather source: {settings.field.source}. Scenario: {SCENARIO}.",
        "",
        "| Metric | Paper | Match median | Off | Check median | Off | Check range |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, paper in reported.items():
        values = [getattr(row, name) for row in check_rows]
        lines.append(
            f"| {name} | {paper} | {match[name]:g} | {match_off[name]:.1%} | {check[name]:g} "
            f"| {check_off[name]:.1%} | {min(values)} to {max(values)} |"
        )
    lines += ["", "| Field value | Used |", "|---|---|"]
    lines += [
        f"| {name} | {getattr(settings.field, name)} |"
        for name, _ in settings.match_baseline.ranges
    ]
    return "\n".join(lines) + "\n"


def write_baseline_report(settings: Settings) -> tuple[Path, str]:
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        match_rows = run_seeds(settings, settings.seeds.match, pool)
        check_rows = run_seeds(settings, settings.seeds.check, pool)
    write_runs(settings.output.results_folder, EXPERIMENT, [*match_rows, *check_rows])
    report = build_report(settings, match_rows, check_rows)
    path = settings.output.reports_folder / "baseline.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path, report
