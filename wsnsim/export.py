from pathlib import Path

from wsnsim.experiments import Run, simulate
from wsnsim.final_runs import write_final
from wsnsim.results import RunRow, write_nodes
from wsnsim.settings import Settings


def export_one(settings: Settings, run: Run) -> RunRow:
    row, nodes, measured = simulate(settings, run)
    write_nodes(settings.output.results_folder, row, nodes, measured)
    return row


def write_export(settings: Settings) -> tuple[Path, Path, str]:
    runs_path, summary = write_final(settings, export_one)
    tables_path = settings.output.reports_folder / "final_tables.md"
    tables_path.parent.mkdir(parents=True, exist_ok=True)
    tables_path.write_text(summary, encoding="utf-8")
    return tables_path, runs_path, summary
