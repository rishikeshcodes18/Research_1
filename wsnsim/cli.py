import argparse
import logging
import sys
from pathlib import Path

import yaml

from wsnsim.errors import WsnSimError
from wsnsim.match_baseline import is_match, tune_field, write_baseline_report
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wsnsim")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="show the loaded settings").set_defaults(run=check)
    match = commands.add_parser("baseline", help="our numbers next to the paper's")
    match.add_argument("--tune", action="store_true", help="search the six field values")
    match.set_defaults(run=baseline)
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
