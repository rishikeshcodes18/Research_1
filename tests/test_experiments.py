from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from wsnsim import match_baseline
from wsnsim.experiments import Run, run_all, run_one
from wsnsim.results import write_runs
from wsnsim.settings import Settings, load_settings

ROOT = Path(__file__).parents[1]
SETTINGS = load_settings(ROOT / "config.yaml")


def small_settings() -> Settings:
    network = SETTINGS.network
    sizes = {
        name: getattr(network, name).model_copy(update={"max_rounds": 200})
        for name in ("match_field", "main_field")
    }
    plugin = {"plugin_path": ROOT / "wsnsim" / "plugin_template.py"}
    return SETTINGS.model_copy(
        update={
            "network": network.model_copy(update=sizes),
            "field": SETTINGS.field.model_copy(update={"source": "stand_in"}),
            "engine": SETTINGS.engine.model_copy(update=plugin),
        }
    )


def make_run(**changes: object) -> Run:
    values = {
        "experiment": "trial",
        "router": "regions",
        "sending_rule": "paper",
        "forwarding": "own_trigger",
        "scenario": "good",
        "field_size": "match_field",
        "seed": 1001,
    }
    return Run(**values | changes)


def mixed_runs() -> list[Run]:
    runs = [
        make_run(sending_rule=rule, forwarding="always", scenario="some_noisy", seed=seed)
        for rule, seed in product(("paper", "plain", "hesitant"), (1002, 1001))
    ]
    runs += [make_run(router=name, forwarding="always") for name in ("direct", "leach", "deec")]
    return [*runs, make_run(), make_run(field_size="main_field")]


def runs_csv(folder: Path, runs: list[Run], processes: int) -> str:
    with ProcessPoolExecutor(processes) as pool:
        rows = run_all(small_settings(), runs, pool)
    return write_runs(folder, "trial", rows).read_text(encoding="utf-8")


def test_one_and_eight_processes_give_identical_rows(tmp_path: Path) -> None:
    runs = mixed_runs()
    single = runs_csv(tmp_path / "single", runs, 1)
    assert single == runs_csv(tmp_path / "eight", runs, 8)
    lines = single.splitlines()[1:]
    assert [line.split(",")[1:5] for line in lines] == [
        [run.router, run.sending_rule, run.forwarding, run.scenario] for run in runs
    ]


def test_paper_run_equals_the_baseline_run() -> None:
    settings = small_settings()
    row = run_one(settings, make_run(experiment="baseline"))
    assert row == match_baseline.run_seed(settings, 1001)


def test_the_sending_rule_and_its_settings_change_the_result() -> None:
    settings = small_settings()
    plain = settings.sending.plain.model_copy(update={"timer_rounds": 1})
    sending = settings.sending.model_copy(update={"plain": plain})
    every_round = settings.model_copy(update={"sending": sending})
    run = make_run(sending_rule="plain", forwarding="always")
    assert run_one(every_round, run).send_rate == 1.0
    assert run_one(settings, run).send_rate < 1.0
