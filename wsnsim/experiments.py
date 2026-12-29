from collections.abc import Callable, Sequence
from concurrent.futures import Executor
from functools import partial
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, NonNegativeInt

from wsnsim.engine import run_blocks
from wsnsim.field import build_field_config, load_field
from wsnsim.match_baseline import NOISE_STREAM, PLACEMENT_STREAM, ROUTER_STREAM
from wsnsim.metrics import Measured, measure_run
from wsnsim.network import Nodes, place_nodes
from wsnsim.results import RunRow
from wsnsim.routing import load_router
from wsnsim.sending import SendRule, every_round_rule, hesitant_rule, paper_rule, plain_rule
from wsnsim.settings import Settings


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    experiment: str
    router: str
    sending_rule: Literal["paper", "plain", "hesitant", "every_round"]
    forwarding: Literal["own_trigger", "always"]
    scenario: Literal["good", "some_noisy", "many_noisy", "few_very_noisy"]
    field_size: Literal["match_field", "main_field"]
    seed: NonNegativeInt


def build_rule(settings: Settings, name: str) -> SendRule:
    if name == "paper":
        return paper_rule(settings.paper)
    if name == "every_round":
        return every_round_rule(settings.paper)
    build = plain_rule if name == "plain" else hesitant_rule
    return build(settings.paper, settings.sending)


def simulate(settings: Settings, run: Run) -> tuple[RunRow, Nodes, Measured]:
    paper, size = settings.paper, getattr(settings.network, run.field_size)
    scenario = getattr(settings.scenarios, run.scenario)
    field = load_field(build_field_config(settings.field, paper, size, scenario), run.seed)
    placement_rng = np.random.default_rng([run.seed, PLACEMENT_STREAM])
    nodes = place_nodes(paper, size, placement_rng)
    router, router_settings = load_router(run.router, settings, size.side)
    blocks = run_blocks(
        paper,
        size,
        nodes,
        field,
        build_rule(settings, run.sending_rule),
        router,
        router_settings,
        run.forwarding == "always",
        settings.engine.block_rounds,
        placement_rng,
        np.random.default_rng([run.seed, NOISE_STREAM]),
        np.random.default_rng([run.seed, ROUTER_STREAM]),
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
    row = RunRow(
        **run.model_dump(exclude={"field_size"}),
        side=size.side,
        capped=measured.capped,
        **measured.metrics.model_dump(),
    )
    return row, nodes, measured


def run_one(settings: Settings, run: Run) -> RunRow:
    return simulate(settings, run)[0]


def run_all(
    settings: Settings,
    runs: Sequence[Run],
    pool: Executor,
    worker: Callable[[Settings, Run], RunRow] = run_one,
) -> list[RunRow]:
    return list(pool.map(partial(worker, settings), runs))
