from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from wsnsim.compare_rules import limit_verdict
from wsnsim.experiments import Run, run_all, run_one
from wsnsim.results import RunRow, write_runs
from wsnsim.routing import load_plugin
from wsnsim.settings import Settings

EXPERIMENT = "final"
FIELD_SIZE = "main_field"
SCENARIOS = ("some_noisy", "good")
PLUGIN_ROUTERS = ("leach", "deec")
TABLE_ROWS = (
    ("leach", "every_round", "always"),
    ("deec", "every_round", "always"),
    ("leach", "hesitant", "always"),
    ("deec", "hesitant", "always"),
    ("regions", "paper", "own_trigger"),
    ("regions", "paper", "always"),
    ("direct", "hesitant", "always"),
    ("regions", "plain", "always"),
    ("regions", "hesitant", "always"),
)
METRIC_FORMATS = {
    "covered_rounds": ".0f",
    "first_dead": ".0f",
    "half_dead": ".0f",
    "all_dead": ".0f",
    "packets_to_bs": ".0f",
    "caught_share": ".4f",
    "error_temperature": ".2f",
    "error_moisture": ".2f",
    "error_humidity": ".2f",
    "send_rate": ".4f",
}

TableRow = tuple[str, str, str]


def missing_routers(plugin_path: Path) -> tuple[str, ...]:
    path = plugin_path.resolve()
    if not path.is_file():
        return PLUGIN_ROUTERS
    module = load_plugin(path)
    return tuple(
        name for name in PLUGIN_ROUTERS if not callable(getattr(module, f"{name}_router", None))
    )


def final_runs(settings: Settings, table_rows: Sequence[TableRow]) -> list[Run]:
    return [
        Run(
            experiment=EXPERIMENT,
            router=router,
            sending_rule=rule,
            forwarding=forwarding,
            scenario=scenario,
            field_size=FIELD_SIZE,
            seed=seed,
        )
        for scenario in SCENARIOS
        for router, rule, forwarding in table_rows
        for seed in settings.seeds.test.values()
    ]


def mean_and_deviation(rows: Sequence[RunRow], name: str) -> str:
    values = [getattr(row, name) for row in rows]
    deviation = np.std(values, ddof=1) if len(values) > 1 else 0.0
    style = METRIC_FORMATS[name]
    return f"{np.mean(values):{style}} ± {deviation:{style}}"


def summary_line(settings: Settings, table_row: TableRow, rows: Sequence[RunRow]) -> str:
    cells = [
        *table_row,
        str(len(rows)),
        *(mean_and_deviation(rows, name) for name in METRIC_FORMATS),
        str(sum(row.capped for row in rows)),
        limit_verdict(settings, rows),
    ]
    return f"| {' | '.join(cells)} |"


def scenario_table(
    settings: Settings, scenario: str, table_rows: Sequence[TableRow], rows: Sequence[RunRow]
) -> list[str]:
    headers = [
        "router",
        "sending rule",
        "forwarding",
        "runs",
        *METRIC_FORMATS,
        "capped runs",
        "holds limits",
    ]
    lines = [
        f"## Scenario {scenario}",
        "",
        f"| {' | '.join(headers)} |",
        "|" + "---|" * len(headers),
    ]
    for table_row in table_rows:
        group = [
            row
            for row in rows
            if row.scenario == scenario
            and (row.router, row.sending_rule, row.forwarding) == table_row
        ]
        lines.append(summary_line(settings, table_row, group))
    return lines


def rule_line(settings: Settings, name: str) -> str:
    values = getattr(settings.sending, name).model_dump()
    return f"- {name}: " + ", ".join(f"{key} {value}" for key, value in values.items())


def build_summary(
    settings: Settings,
    table_rows: Sequence[TableRow],
    waiting: Sequence[TableRow],
    rows: Sequence[RunRow],
) -> str:
    limits = settings.limits
    errors = ", ".join(f"{limit:g}" for limit in limits.max_error)
    lines = [
        "# Final runs",
        "",
        f"Main field, {settings.seeds.test.count} test seeds, weather source "
        f"{settings.field.source}. Cells are mean ± standard deviation. Limits are checked on "
        f"the mean over the test seeds: caught_share at least {limits.caught_share:g}, errors "
        f"(temperature, moisture, humidity) at most {errors}.",
        "",
        "Sending settings used:",
        "",
        rule_line(settings, "plain"),
        rule_line(settings, "hesitant"),
    ]
    for scenario in SCENARIOS:
        lines += ["", *scenario_table(settings, scenario, table_rows, rows)]
    if waiting:
        lines += [
            "",
            "## Missing rows",
            "",
            f"Not run, the router is missing from {settings.engine.plugin_path.as_posix()} "
            "(router, sending rule, forwarding):",
            "",
            *(f"- {', '.join(table_row)}" for table_row in waiting),
        ]
    return "\n".join(lines) + "\n"


def write_final(
    settings: Settings, worker: Callable[[Settings, Run], RunRow] = run_one
) -> tuple[Path, str]:
    missing = missing_routers(settings.engine.plugin_path)
    table_rows = [row for row in TABLE_ROWS if row[0] not in missing]
    waiting = [row for row in TABLE_ROWS if row[0] in missing]
    with ProcessPoolExecutor(settings.tuning.processes) as pool:
        rows = run_all(settings, final_runs(settings, table_rows), pool, worker)
    path = write_runs(settings.output.results_folder, EXPERIMENT, rows)
    return path, build_summary(settings, table_rows, waiting, rows)
