import csv
import logging
import textwrap
from collections.abc import Mapping, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path

import numpy as np
import yaml
from deap import base, creator, tools
from pydantic import BaseModel, ConfigDict

from wsnsim.experiments import run_one
from wsnsim.settings import Settings, TuningRanges
from wsnsim.tune_rules import (
    MILD_KEYS,
    RULE_KEYS,
    RULES,
    SCENARIO,
    RuleName,
    score_rows,
    starting_points,
    tuning_runs,
    with_rule,
)

logger = logging.getLogger(__name__)

COLUMNS = ("rule", "generation", "best", "mean")

creator.create("WsnFitness", base.Fitness, weights=(1.0,))
creator.create("WsnIndividual", list, fitness=creator.WsnFitness)

Genes = list[int | float]


class GaWinner(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule: RuleName
    values: dict[str, int | float]
    score: float
    evaluations: int


Winners = Mapping[str, GaWinner]


def gene_keys(name: RuleName) -> tuple[str, ...]:
    return (*MILD_KEYS, *RULE_KEYS[name])


def repair(ranges: TuningRanges, name: RuleName, genes: Sequence[float]) -> Genes:
    repaired = []
    for key, gene in zip(gene_keys(name), genes, strict=True):
        low, high = getattr(ranges, key)
        clipped = min(max(gene, low), high)
        repaired.append(round(float(clipped)) if isinstance(low, int) else float(clipped))
    return repaired


def random_genes(ranges: TuningRanges, name: RuleName, rng: np.random.Generator) -> Genes:
    genes = []
    for key in gene_keys(name):
        low, high = getattr(ranges, key)
        if isinstance(low, int):
            genes.append(int(rng.integers(low, high, endpoint=True)))
        else:
            genes.append(float(rng.uniform(low, high)))
    return genes


def initial_genes(settings: Settings, name: RuleName, rng: np.random.Generator) -> list[Genes]:
    ranges, size = settings.tuning.ranges, settings.tuning.ga.population
    population = []
    for point in starting_points(settings, name):
        genes = repair(ranges, name, [point[key] for key in gene_keys(name)])
        if genes not in population:
            population.append(genes)
    population = population[:size]
    while len(population) < size:
        population.append(random_genes(ranges, name, rng))
    return population


def select_tournament(population: Sequence[list], size: int, rng: np.random.Generator) -> list:
    entrants = [population[index] for index in rng.integers(len(population), size=size)]
    return max(entrants, key=lambda individual: individual.fitness)


def blend(first: list, second: list, alpha: float, rng: np.random.Generator) -> None:
    for index, (a, b) in enumerate(zip(first, second, strict=True)):
        gamma = (1.0 + 2.0 * alpha) * rng.random() - alpha
        first[index] = (1.0 - gamma) * a + gamma * b
        second[index] = gamma * a + (1.0 - gamma) * b


def mutate(
    individual: list, ranges: TuningRanges, name: RuleName, step: float, rng: np.random.Generator
) -> None:
    for index, key in enumerate(gene_keys(name)):
        low, high = getattr(ranges, key)
        individual[index] += float(rng.normal(0.0, step * (high - low)))


def breed(
    settings: Settings, name: RuleName, population: Sequence[list], rng: np.random.Generator
) -> tuple[list, list]:
    ga, ranges = settings.tuning.ga, settings.tuning.ranges
    kept = [deepcopy(best) for best in tools.selBest(population, ga.kept_best)]
    children = [
        deepcopy(select_tournament(population, ga.tournament, rng))
        for _ in range(ga.population - len(kept))
    ]
    for first, second in zip(children[::2], children[1::2], strict=False):
        if rng.random() < ga.crossover_chance:
            blend(first, second, ga.blend_alpha, rng)
            first[:] = repair(ranges, name, first)
            second[:] = repair(ranges, name, second)
    for child in children:
        if rng.random() < ga.mutation_chance:
            mutate(child, ranges, name, ga.mutation_step, rng)
            child[:] = repair(ranges, name, child)
    return kept, children


def score_batch(
    settings: Settings, name: RuleName, batch: Sequence[Genes], pool: Executor
) -> list[float]:
    candidates = [
        with_rule(settings, name, dict(zip(gene_keys(name), genes, strict=True))) for genes in batch
    ]
    jobs = [(candidate, run) for candidate in candidates for run in tuning_runs(candidate, name)]
    rows = list(pool.map(run_one, *zip(*jobs, strict=True)))
    seeds = settings.seeds.tuning.count
    return [
        score_rows(rows[start : start + seeds], settings.limits)
        for start in range(0, len(rows), seeds)
    ]


def assign_scores(
    settings: Settings, name: RuleName, individuals: Sequence[list], pool: Executor
) -> int:
    scores = score_batch(settings, name, [list(one) for one in individuals], pool)
    for individual, score in zip(individuals, scores, strict=True):
        individual.fitness.values = (score,)
    return len(scores)


def record(history: tools.Logbook, name: RuleName, generation: int, population: list) -> None:
    scores = [individual.fitness.values[0] for individual in population]
    best, mean = max(scores), float(np.mean(scores))
    history.record(rule=name, generation=generation, best=best, mean=mean)
    logger.info("%s generation %d: best %.6g, mean %.6g", name, generation, best, mean)


def search_rule(
    settings: Settings, name: RuleName, pool: Executor
) -> tuple[GaWinner, tools.Logbook]:
    ga = settings.tuning.ga
    rng = np.random.default_rng(ga.seed)
    population = [creator.WsnIndividual(genes) for genes in initial_genes(settings, name, rng)]
    evaluations = assign_scores(settings, name, population, pool)
    history = tools.Logbook()
    record(history, name, 0, population)
    for generation in range(1, ga.generations + 1):
        kept, children = breed(settings, name, population, rng)
        evaluations += assign_scores(settings, name, children, pool)
        population = kept + children
        record(history, name, generation, population)
    best = tools.selBest(population, 1)[0]
    winner = GaWinner(
        rule=name,
        values=dict(zip(gene_keys(name), best, strict=True)),
        score=best.fitness.values[0],
        evaluations=evaluations,
    )
    return winner, history


def run_search(settings: Settings, pool: Executor) -> tuple[Winners, list[dict]]:
    winners, history = {}, []
    for name in RULES:
        winners[name], logbook = search_rule(settings, name, pool)
        history += logbook
    return winners, history


def write_convergence(folder: Path, history: Sequence[Mapping]) -> Path:
    path = folder / "ga" / "convergence.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(history)
    return path


def yaml_block(settings: Settings, winners: Winners) -> str:
    rules = {
        name: getattr(with_rule(settings, name, winners[name].values).sending, name).model_dump(
            mode="json"
        )
        for name in RULES
    }
    return textwrap.indent(yaml.safe_dump(rules, sort_keys=False, default_flow_style=None), "  ")


def convergence_table(history: Sequence[Mapping]) -> list[str]:
    plain, hesitant = ([row for row in history if row["rule"] == name] for name in RULES)
    lines = [
        "| Generation | Plain best | Plain mean | Hesitant best | Hesitant mean |",
        "|---|---|---|---|---|",
    ]
    for first, second in zip(plain, hesitant, strict=True):
        cells = " | ".join(f"{row[key]:.6g}" for row in (first, second) for key in ("best", "mean"))
        lines.append(f"| {first['generation']} | {cells} |")
    return lines


def build_report(settings: Settings, winners: Winners, history: Sequence[Mapping]) -> str:
    ga = settings.tuning.ga
    lines = [
        "# GA tuning",
        "",
        f"Main field, regions router, always forwarding. Weather source: {settings.field.source}. "
        f"Scenario {SCENARIO}, {settings.seeds.tuning.count} tuning seeds.",
        "",
        "GA settings: " + ", ".join(f"{key} {value}" for key, value in ga.model_dump().items()),
        "",
        "## Winners",
        "",
        "A score below 0 means a tuning limit is broken. Otherwise it is the mean covered_rounds.",
        "",
        "| Rule | Evaluations | Score | Holds tuning limits |",
        "|---|---|---|---|",
    ]
    for name in RULES:
        winner = winners[name]
        holds = "no" if winner.score < 0 else "yes"
        lines.append(f"| {name} | {winner.evaluations} | {winner.score!r} | {holds} |")
    lines += [
        "",
        "Paste under `sending:` in config.yaml, in place of `plain` and `hesitant`:",
        "",
        "```yaml",
        yaml_block(settings, winners).rstrip(),
        "```",
        "",
        "## Best and mean score per generation",
        "",
        *convergence_table(history),
    ]
    return "\n".join(lines) + "\n"


def write_ga(settings: Settings) -> tuple[Path, str]:
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        winners, history = run_search(settings, pool)
    write_convergence(settings.output.results_folder, history)
    report = build_report(settings, winners, history)
    path = settings.output.reports_folder / "ga.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path, report
