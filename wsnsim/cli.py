import argparse
import logging
import sys
from pathlib import Path

import yaml

from wsnsim.compare_rules import write_comparison
from wsnsim.errors import WsnSimError
from wsnsim.export import write_export
from wsnsim.ga import write_ga
from wsnsim.match_baseline import is_match, tune_field, write_baseline_report
from wsnsim.menu import run_menu
from wsnsim.settings import Settings, load_settings


def check(settings: Settings, arguments: argparse.Namespace) -> None:
    print(yaml.safe_dump(settings.model_dump(mode="json"), sort_keys=False), end="")


def baseline(settings: Settings, arguments: argparse.Namespace) -> None:
    if not arguments.tune:
        path, report = write_baseline_report(settings)
        print(report)
        print(f"written to {path}")
        return
    tuned = tune_field(settings)
    passed = is_match(tuned.deviations, settings.match_baseline.tolerance)
    print(f"{'PASS' if passed else 'FAIL'}: best of {tuned.trials} trials")
    for name, median in tuned.medians.items():
        print(f"{name}: median {median:g}, off {tuned.deviations[name]:.2%}")
    print("field:")
    print(yaml.safe_dump(tuned.values, sort_keys=False), end="")
    if not passed:
        sys.exit(1)


def compare(settings: Settings, arguments: argparse.Namespace) -> None:
    path, report = write_comparison(settings)
    print(report)
    print(f"written to {path}")


def tune(settings: Settings, arguments: argparse.Namespace) -> None:
    path, report = write_ga(settings)
    print(report)
    print(f"written to {path}")


def final(settings: Settings, arguments: argparse.Namespace) -> None:
    tables_path, runs_path, summary = write_export(settings)
    print(summary)
    print(f"written to {tables_path}")
    print(f"written to {runs_path}")
    print(f"node files written to {runs_path.parent}")


def menu(settings: Settings, arguments: argparse.Namespace) -> None:
    run_menu(settings, arguments.field, input, print)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wsnsim")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="show the loaded settings").set_defaults(run=check)
    match = commands.add_parser("baseline", help="our numbers next to the paper's")
    match.add_argument("--tune", action="store_true", help="search the six field values")
    match.set_defaults(run=baseline)
    commands.add_parser("compare", help="plain rule against hesitant rule").set_defaults(
        run=compare
    )
    commands.add_parser("tune", help="GA tuning").set_defaults(run=tune)
    commands.add_parser("final", help="every final table").set_defaults(run=final)
    chooser = commands.add_parser("menu", help="run one algorithm or compare all four")
    chooser.add_argument("--field", choices=("match", "main"), default="match")
    chooser.set_defaults(run=menu)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    arguments = build_parser().parse_args(argv)
    try:
        arguments.run(load_settings(arguments.config), arguments)
    except WsnSimError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
