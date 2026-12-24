from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from wsnsim.cli import main
from wsnsim.errors import ConfigError
from wsnsim.settings import load_settings

CONFIG = Path(__file__).parents[1] / "config.yaml"


def write_changed(folder: Path, change: Callable[[dict], None]) -> Path:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    change(data)
    path = folder / "config.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_real_config_loads() -> None:
    settings = load_settings(CONFIG)
    assert settings.paper.battery_joules == (0.3, 0.6, 0.9)
    assert settings.paper.e_elec == 50.0e-9
    assert list(settings.seeds.test.values())[:2] == [1001, 1002]


@pytest.mark.parametrize(
    ("change", "named"),
    [
        (lambda data: data["field"].update(surprise=1), "field.surprise"),
        (lambda data: data["paper"].update(battery_joules=[0.3, -0.6, 0.9]), "battery_joules.1"),
        (lambda data: data["seeds"]["test"].update(first=104), "seeds.tuning and seeds.test"),
        (lambda data: data["seeds"]["check"].update(first=20), "seeds.match and seeds.check"),
        (lambda data: data["sending"].pop("plain"), "sending.plain"),
    ],
)
def test_bad_config_names_the_key(
    tmp_path: Path, change: Callable[[dict], None], named: str
) -> None:
    with pytest.raises(ConfigError, match=named):
        load_settings(write_changed(tmp_path, change))


def test_touching_seed_lists_are_allowed(tmp_path: Path) -> None:
    path = write_changed(tmp_path, lambda data: data["seeds"]["test"].update(first=105))
    assert load_settings(path).seeds.test.first == 105


@pytest.mark.parametrize("text", [None, "paper: [", ""])
def test_unreadable_config_is_refused(tmp_path: Path, text: str | None) -> None:
    path = tmp_path / "config.yaml"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(path)


def test_check_prints_settings(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--config", str(CONFIG), "check"]) == 0
    printed = yaml.safe_load(capsys.readouterr().out)
    assert printed == load_settings(CONFIG).model_dump(mode="json")


def test_check_reports_bad_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = write_changed(tmp_path, lambda data: data.update(extra_section={}))
    assert main(["--config", str(path), "check"]) == 1
    assert "extra_section" in capsys.readouterr().err
