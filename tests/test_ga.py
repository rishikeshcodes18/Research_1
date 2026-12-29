import csv
import random
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pytest
import yaml
from deap import creator
from pydantic import ValidationError

from wsnsim import cli, ga
from wsnsim.results import RunRow
from wsnsim.settings import HesitantRule, PlainRule, Settings, load_settings
from wsnsim.tune_rules import RULES, RuleName, score_rows, starting_points

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")


def with_ga(settings: Settings = SETTINGS, **changes: float) -> Settings:
    algorithm = settings.tuning.ga.model_copy(update=changes)
    tuning = settings.tuning.model_copy(update={"ga": algorithm})
    return settings.model_copy(update={"tuning": tuning})


def small_settings(folder: Path) -> Settings:
    main = SETTINGS.network.main_field.model_copy(update={"node_multiplier": 1, "max_rounds": 200})
    seeds = SETTINGS.seeds.tuning.model_copy(update={"count": 2})
    output = SETTINGS.output.model_copy(
        update={"results_folder": folder / "results", "reports_folder": folder / "reports"}
    )
    settings = SETTINGS.model_copy(
        update={
            "network": SETTINGS.network.model_copy(update={"main_field": main}),
            "field": SETTINGS.field.model_copy(update={"source": "stand_in"}),
            "seeds": SETTINGS.seeds.model_copy(update={"tuning": seeds}),
            "tuning": SETTINGS.tuning.model_copy(update={"processes": 2}),
            "output": output,
        }
    )
    return with_ga(settings, population=4, generations=1)


def rugged_scores(
    settings: Settings, name: RuleName, batch: Sequence[list], pool: object
) -> list[float]:
    return [float(np.sin(sum(genes) * 7.0) * 100.0) for genes in batch]


def assert_in_ranges(name: str, genes: Sequence[float]) -> None:
    for key, gene in zip(ga.gene_keys(name), genes, strict=True):
        low, high = getattr(SETTINGS.tuning.ranges, key)
        assert low <= gene <= high
        assert type(gene) is type(low)


def best_scores(history: Sequence[dict], name: str) -> list[float]:
    return [row["best"] for row in history if row["rule"] == name]


def drops(scores: Sequence[float]) -> int:
    return sum(later < earlier for earlier, later in zip(scores, scores[1:], strict=False))


def test_the_best_score_never_drops_because_the_best_are_kept(monkeypatch) -> None:
    monkeypatch.setattr(ga, "score_batch", rugged_scores)
    changes = {"population": 8, "generations": 60, "mutation_chance": 1.0, "mutation_step": 0.5}
    _, history = ga.run_search(with_ga(**changes), None)
    _, unkept = ga.run_search(with_ga(**changes, kept_best=0), None)
    for name in RULES:
        assert len(best_scores(history, name)) == 61
        assert drops(best_scores(history, name)) == 0
        assert drops(best_scores(unkept, name)) > 0


def test_kept_individuals_are_copied_and_not_changed() -> None:
    settings = with_ga(
        population=7, kept_best=3, crossover_chance=1.0, mutation_chance=1.0, mutation_step=0.5
    )
    rng = np.random.default_rng(1)
    population = [
        creator.WsnIndividual(genes) for genes in ga.initial_genes(settings, "plain", rng)
    ]
    for score, individual in enumerate(population):
        individual.fitness.values = (float(score),)
    before = [list(individual) for individual in population]
    kept, children = ga.breed(settings, "plain", population, rng)
    assert [list(one) for one in kept] == before[:-4:-1]
    assert [one.fitness.values[0] for one in kept] == [6.0, 5.0, 4.0]
    assert [list(one) for one in population] == before
    assert all(one is not other for one in kept + children for other in population)
    assert len(children) == 4


def limit_row(**changes: float) -> RunRow:
    values = dict.fromkeys(("first_dead", "half_dead", "all_dead", "packets_to_bs"), 1)
    values |= dict.fromkeys(("type_first_dead", "type_half_dead", "type_all_dead"), (1, 1, 1))
    values |= {
        "events_counted": 1,
        "events_caught": 1,
        "covered_rounds": 50000,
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


def test_a_broken_limit_never_beats_a_setting_that_holds_them_all(monkeypatch) -> None:
    holding = score_rows([limit_row(covered_rounds=0)], SETTINGS.limits)
    broken = score_rows([limit_row(caught_share=0.9599999)], SETTINGS.limits)
    assert broken < 0 <= holding
    good = starting_points(SETTINGS, "plain")[1]["mild_temperature"]

    def limit_scores(
        settings: Settings, name: RuleName, batch: Sequence[list], pool: object
    ) -> list[float]:
        return [holding if genes[0] == good else broken for genes in batch]

    monkeypatch.setattr(ga, "score_batch", limit_scores)
    settings = with_ga(population=6, generations=5, kept_best=1, mutation_chance=1.0)
    winner, history = ga.search_rule(settings, "plain", None)
    assert winner.score == holding
    assert winner.values["mild_temperature"] == good
    assert best_scores(history, "plain") == [holding] * 6
    pair = [creator.WsnIndividual([1]), creator.WsnIndividual([2])]
    pair[0].fitness.values, pair[1].fitness.values = (broken,), (holding,)
    rng = np.random.default_rng(0)
    picks = [ga.select_tournament(pair, 20, rng) for _ in range(20)]
    assert all(pick is pair[1] for pick in picks)


def test_the_same_seed_repeats_without_touching_global_random_state(monkeypatch) -> None:
    monkeypatch.setattr(ga, "score_batch", rugged_scores)
    settings = with_ga(population=10, generations=8)
    python_state, numpy_state = random.getstate(), np.random.get_state()
    first = ga.run_search(settings, None)
    second = ga.run_search(settings, None)
    assert first == second
    assert random.getstate() == python_state
    for before, after in zip(numpy_state, np.random.get_state(), strict=True):
        assert np.array_equal(before, after)
    assert ga.run_search(with_ga(settings, seed=12), None) != first
    assert ga.search_rule(settings, "hesitant", None)[0] == first[0]["hesitant"]


def test_evaluations_are_equal_counted_and_inside_the_ranges(monkeypatch) -> None:
    received = {name: [] for name in RULES}

    def counting_scores(
        settings: Settings, name: RuleName, batch: Sequence[list], pool: object
    ) -> list[float]:
        received[name] += batch
        return rugged_scores(settings, name, batch, pool)

    monkeypatch.setattr(ga, "score_batch", counting_scores)
    settings = with_ga(
        population=9, generations=15, crossover_chance=0.5, mutation_chance=0.5, mutation_step=1.0
    )
    winners, _ = ga.run_search(settings, None)
    for name in RULES:
        assert winners[name].evaluations == len(received[name]) == 9 + 15 * 7
        for genes in received[name]:
            assert_in_ranges(name, genes)


def test_the_first_population_holds_the_shared_starting_points() -> None:
    for name in RULES:
        population = ga.initial_genes(SETTINGS, name, np.random.default_rng(1))
        assert len(population) == SETTINGS.tuning.ga.population
        for genes, point in zip(population, starting_points(SETTINGS, name), strict=False):
            assert genes == [point[key] for key in ga.gene_keys(name)]
        single = ga.initial_genes(with_ga(population=1), name, np.random.default_rng(1))
        assert single == population[:1]


@pytest.mark.parametrize("changes", [{"kept_best": 0}, {"kept_best": 40}, {"blend_alpha": -1}])
def test_unusable_ga_settings_are_refused(changes: dict) -> None:
    data = SETTINGS.tuning.ga.model_dump() | changes
    with pytest.raises(ValidationError, match=next(iter(changes))):
        type(SETTINGS.tuning.ga).model_validate(data)


def test_the_yaml_block_loads_back_to_the_winners_exactly() -> None:
    values = {
        "plain": {
            "mild_temperature": 0.1 + 0.2 + 3.0,
            "mild_moisture": 15.400000000000002,
            "mild_humidity": 11.0,
            "timer_rounds": 65,
            "window": 4,
        },
        "hesitant": {
            "mild_temperature": 4.299999999999999,
            "mild_moisture": 13.5,
            "mild_humidity": 12.6,
            "timer_rounds": 86,
            "noise_factor": 2 / 3,
            "max_window": 10,
        },
    }
    winners = {
        name: ga.GaWinner(rule=name, values=values[name], score=1.0, evaluations=1)
        for name in RULES
    }
    history = [{"rule": name, "generation": 0, "best": 1.0, "mean": 0.0} for name in RULES]
    report = ga.build_report(SETTINGS, winners, history)
    loaded = yaml.safe_load(report.split("```yaml\n")[1].split("```")[0])
    for name, model in (("plain", PlainRule), ("hesitant", HesitantRule)):
        expected = dict(values[name])
        limits = tuple(expected.pop(key) for key in ga.MILD_KEYS)
        assert model.model_validate(loaded[name]) == model(mild_limits=limits, **expected)
        assert type(loaded[name]["timer_rounds"]) is int


def test_the_tune_command_writes_the_report_and_the_convergence(tmp_path: Path, capsys) -> None:
    settings = small_settings(tmp_path)
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump(settings.model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["--config", str(config), "tune"]) == 0
    report = (tmp_path / "reports" / "ga.md").read_text(encoding="utf-8")
    assert report in capsys.readouterr().out
    with (tmp_path / "results" / "ga" / "convergence.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert list(rows[0]) == list(ga.COLUMNS)
    assert [(row["rule"], row["generation"]) for row in rows] == [
        (name, str(generation)) for name in RULES for generation in (0, 1)
    ]
    with ProcessPoolExecutor(2) as pool:
        winners, _ = ga.run_search(settings, pool)
    assert ga.yaml_block(settings, winners) in report
    for winner in winners.values():
        assert winner.evaluations == 4 + 1 * 2
        assert f"| {winner.rule} | 6 | {winner.score!r} |" in report
