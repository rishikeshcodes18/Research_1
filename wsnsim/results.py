import csv
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import numpy as np

from wsnsim.metrics import Measured, Metrics
from wsnsim.network import Nodes


class RunRow(Metrics):
    experiment: str
    router: str
    sending_rule: str
    forwarding: Literal["own_trigger", "always"]
    scenario: str
    side: float
    seed: int
    capped: bool


RUN_KEYS = tuple(name for name in RunRow.model_fields if name not in Metrics.model_fields)


def flat_row(row: RunRow) -> dict:
    values = row.model_dump()
    flat = {}
    for name in (*RUN_KEYS, *Metrics.model_fields):
        value = values[name]
        if isinstance(value, tuple):
            flat |= {f"{name}_{index}": item for index, item in enumerate(value)}
        else:
            flat[name] = value
    return flat


def experiment_folder(results_folder: Path, experiment: str) -> Path:
    folder = results_folder / experiment
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def write_runs(results_folder: Path, experiment: str, rows: Sequence[RunRow]) -> Path:
    path = experiment_folder(results_folder, experiment) / "runs.csv"
    flat = [flat_row(row) for row in rows]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    return path


def write_nodes(results_folder: Path, row: RunRow, nodes: Nodes, measured: Measured) -> Path:
    parts = (row.router, row.sending_rule, row.forwarding, row.scenario, row.seed)
    name = f"nodes_{'_'.join(map(str, parts))}.npz"
    path = experiment_folder(results_folder, row.experiment) / name
    np.savez(
        path,
        x=nodes.positions[:, 0],
        y=nodes.positions[:, 1],
        node_type=nodes.type_index,
        sensing_range=measured.sensing_range,
        death_round=measured.death_round,
        cell_end=measured.cell_end,
    )
    return path
