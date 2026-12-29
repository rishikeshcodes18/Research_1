from collections.abc import Callable, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from functools import partial

import numpy as np

from wsnsim.engine import run_blocks
from wsnsim.field import build_field_config, load_field
from wsnsim.match_baseline import NOISE_STREAM, PLACEMENT_STREAM, ROUTER_STREAM
from wsnsim.metrics import measure_run
from wsnsim.network import place_nodes
from wsnsim.results import RunRow
from wsnsim.routing import ROUTER_NAMES, load_router
from wsnsim.sending import paper_rule
from wsnsim.settings import FieldSize, Settings

EXPERIMENT = "menu"
SCENARIO = "good"
SENDING_RULE = "paper"
PAPER_ROUTER = "regions"
RUN_ALL_CHOICE = str(len(ROUTER_NAMES) + 1)
EXIT_CHOICE = "0"
CHOICES = {str(number): (name,) for number, name in enumerate(ROUTER_NAMES, 1)}
CHOICES[RUN_ALL_CHOICE] = ROUTER_NAMES
MENU = "\n".join(
    [
        "",
        "1 Regions (paper's protocol)",
        "2 Direct",
        "3 LEACH",
        "4 DEEC",
        f"{RUN_ALL_CHOICE} Run all four and compare",
        f"{EXIT_CHOICE} Exit",
    ]
)
HEADERS = (
    "Algorithm",
    "Forwarding",
    "First dead",
    "Half dead",
    "All dead",
    "Packets to BS",
    "Covered rounds",
    "Caught %",
)
TEXT_COLUMNS = 2


def run_seed(settings: Settings, size: FieldSize, router_name: str, seed: int) -> RunRow:
    paper, forward_always = settings.paper, router_name != PAPER_ROUTER
    scenario = getattr(settings.scenarios, SCENARIO)
    field = load_field(build_field_config(settings.field, paper, size, scenario), seed)
    placement_rng = np.random.default_rng([seed, PLACEMENT_STREAM])
    nodes = place_nodes(paper, size, placement_rng)
    router, router_settings = load_router(router_name, settings, size.side)
    blocks = run_blocks(
        paper,
        size,
        nodes,
        field,
        paper_rule(paper),
        router,
        router_settings,
        forward_always,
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
        router=router_name,
        sending_rule=SENDING_RULE,
        forwarding="always" if forward_always else "own_trigger",
        scenario=SCENARIO,
        side=size.side,
        seed=seed,
        capped=measured.capped,
        **measured.metrics.model_dump(),
    )


def table_cells(rows: Sequence[RunRow]) -> tuple[str, ...]:
    def mean(name: str) -> float:
        return float(np.mean([getattr(row, name) for row in rows]))

    capped_mark = ">=" if any(row.capped for row in rows) else ""
    return (
        rows[0].router,
        rows[0].forwarding,
        f"{mean('first_dead'):.1f}",
        f"{mean('half_dead'):.1f}",
        f"{capped_mark}{mean('all_dead'):.1f}",
        f"{mean('packets_to_bs'):.1f}",
        f"{mean('covered_rounds'):.1f}",
        f"{100 * mean('caught_share'):.1f}",
    )


def build_table(results: Sequence[Sequence[RunRow]]) -> str:
    first = results[0][0]
    title = (
        f"Field side {first.side:g} m, scenario {first.scenario}, "
        f"sending rule {first.sending_rule}, mean of {len(results[0])} seeds"
    )
    lines = [HEADERS, *(table_cells(rows) for rows in results)]
    widths = [max(len(cell) for cell in column) for column in zip(*lines, strict=True)]
    aligned = (
        "  ".join(
            cell.ljust(width) if index < TEXT_COLUMNS else cell.rjust(width)
            for index, (cell, width) in enumerate(zip(line, widths, strict=True))
        )
        for line in lines
    )
    return "\n".join([title, *aligned])


def run_algorithm(
    settings: Settings, size: FieldSize, router_name: str, pool: Executor
) -> list[RunRow]:
    worker = partial(run_seed, settings, size, router_name)
    return list(pool.map(worker, settings.seeds.test.values()))


def run_choice(
    settings: Settings, size: FieldSize, names: Sequence[str], write: Callable[[str], None]
) -> str:
    results = []
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        for name in names:
            if len(names) > 1:
                write(f"running {name}...")
            results.append(run_algorithm(settings, size, name, pool))
    return build_table(results)


def run_menu(
    settings: Settings,
    field_name: str,
    read: Callable[[str], str],
    write: Callable[[str], None],
) -> None:
    size = getattr(settings.network, f"{field_name}_field")
    while True:
        write(MENU)
        try:
            choice = read("Choice: ").strip()
        except EOFError:
            return
        if choice == EXIT_CHOICE:
            return
        if choice not in CHOICES:
            write(f"invalid choice {choice!r}, type a number from 0 to {RUN_ALL_CHOICE}")
            continue
        write(run_choice(settings, size, CHOICES[choice], write))
