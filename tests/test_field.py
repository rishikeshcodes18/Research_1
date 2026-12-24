from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from wsnsim.errors import FieldFormatError, GeneratorError
from wsnsim.field import build_field_config, check_field, load_field
from wsnsim.settings import FieldSize, Scenario, load_settings
from wsnsim.stand_in_field import make_field

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")
SMALL = FieldSize(side=100.0, node_multiplier=1, max_rounds=200)

FRIEND = """
import numpy as np


def make_field(config, seed):
    nodes = sum(config["nodes_per_region"])
    return {
        "truth": np.full((config["rounds"], REGIONS, 3), seed, dtype=np.float32),
        "node_offset": np.zeros((nodes, 3), dtype=np.float32),
        "node_noise": np.ones((nodes, 3), dtype=np.float32),
        "events": [{"start_round": np.int64(1), "length": 2, "kind": "rain", "region": 0}],
    }
"""


def small_config(scenario: Scenario = SETTINGS.scenarios.good, **changes: object) -> dict:
    return build_field_config(SETTINGS.field, SETTINGS.paper, SMALL, scenario) | changes


def friend_config(folder: Path, text: str) -> dict:
    path = folder / "generator.py"
    path.write_text(text, encoding="utf-8")
    return small_config(source="friend", generator_path=str(path))


def test_config_dict_holds_multiplied_counts_and_scenario() -> None:
    config = build_field_config(
        SETTINGS.field,
        SETTINGS.paper,
        SETTINGS.network.main_field,
        SETTINGS.scenarios.few_very_noisy,
    )
    assert config["nodes_per_region"] == [40] * 4 + [24] * 4 + [144]
    assert config["rounds"] == SETTINGS.network.main_field.max_rounds
    assert (config["bad_share"], config["bad_factor"]) == (0.3, 6.0)


def test_same_seed_gives_identical_arrays() -> None:
    first, again, other = (load_field(small_config(), seed) for seed in (3, 3, 4))
    for name in ("truth", "node_offset", "node_noise"):
        assert np.array_equal(getattr(first, name), getattr(again, name))
    assert first.events == again.events
    assert not np.array_equal(first.truth, other.truth)
    assert first.truth.shape == (200, 9, 3)
    assert first.node_noise.shape == (100, 3)
    assert first.truth.dtype == np.float32


def test_weather_follows_the_formulas() -> None:
    config = small_config(
        region_temperature_spread=0.0,
        day_drift_spread=0.0,
        humidity_spread=0.0,
        drying_speed_spread=0.0,
        start_moisture=[60.0, 60.0],
    )
    truth = load_field(config, 1).truth
    t = np.arange(200)
    temperature = config["base_temperature"] + config["daily_swing"] * np.sin(
        2 * np.pi * (t - 36) / 96
    )
    fall = 0.05 + 0.02 * np.maximum(0.0, (temperature - 25) / 10)
    assert truth[:, 0, 0] == pytest.approx(temperature, abs=1e-4)
    assert truth[:, 0, 1] == pytest.approx(60 - np.cumsum(fall), abs=1e-4)
    assert truth[:, 0, 2] == pytest.approx(65 - 2.2 * (temperature - 28), abs=1e-4)


def test_regions_differ_in_temperature() -> None:
    truth = load_field(small_config(), 1).truth
    assert len(np.unique(truth[0, :, 0])) == 9


def test_bad_share_of_nodes_gets_the_factor() -> None:
    config = small_config(SETTINGS.scenarios.few_very_noisy)
    noise = load_field(config, 1).node_noise
    base = config["sensor_noise"] * np.array(config["noise_base"])
    bad = np.isclose(noise, 6 * base).all(axis=1)
    assert bad.sum() == 30
    assert np.allclose(noise[~bad], base)


def test_irrigation_raises_moisture() -> None:
    config = small_config(
        irrigation_level=50.0,
        irrigation_spread=0.0,
        irrigation_level_range=[3.0, 100.0],
        start_moisture=[50.2, 50.2],
    )
    field = load_field(config, 1)
    assert field.events
    for event in field.events:
        moisture = field.truth[:, event.region, 1]
        before = event.start_round - 2
        gain = moisture[before + event.length] - moisture[before]
        assert event.kind == "irrigation"
        assert 0 < gain < config["irrigation_rise"] * event.length / 8


def test_friend_source_loads_the_file(tmp_path: Path) -> None:
    config = friend_config(tmp_path, FRIEND.replace("REGIONS", "9"))
    field = load_field(config, 7)
    assert np.all(field.truth == 7)
    assert field.events[0].kind == "rain"
    assert not (tmp_path / "__pycache__").exists()


def test_wrong_shape_names_both_shapes(tmp_path: Path) -> None:
    config = friend_config(tmp_path, FRIEND.replace("REGIONS", "8"))
    with pytest.raises(FieldFormatError) as error:
        load_field(config, 1)
    assert str(error.value) == "truth has shape (200, 8, 3), expected (200, 9, 3)"


@pytest.mark.parametrize(
    ("change", "named"),
    [
        (lambda data: data.pop("node_noise"), "missing: node_noise"),
        (lambda data: data.update(surprise=1), "surprise"),
        (lambda data: data.update(truth=data["truth"].tolist()), "truth is list"),
        (lambda data: data.update(node_offset=data["node_offset"][1:]), r"\(99, 3\)"),
        (lambda data: data.update(truth=data["truth"].astype(np.float64)), "float64"),
        (lambda data: data["truth"].__setitem__((0, 0, 0), 50.5), "truth is out of range"),
        (lambda data: data["truth"].__setitem__((0, 0, 1), -1), "truth is out of range"),
        (lambda data: data["truth"].__setitem__((0, 0, 2), 101), "truth is out of range"),
        (lambda data: data["truth"].__setitem__((0, 0, 0), np.nan), "truth .* not finite"),
        (lambda data: data["node_offset"].__setitem__((0, 0), np.inf), "node_offset .* finite"),
        (lambda data: data["node_noise"].__setitem__((0, 0), -0.1), "node_noise is out of"),
        (lambda data: data["events"].append({"kind": "rain"}), "start_round"),
    ],
)
def test_bad_result_is_refused(change: Callable[[dict], object], named: str) -> None:
    config = small_config()
    result = make_field(config, 1)
    change(result)
    with pytest.raises(FieldFormatError, match=named):
        check_field(result, config)


def test_missing_generator_file_is_refused(tmp_path: Path) -> None:
    config = small_config(source="friend", generator_path=str(tmp_path / "none.py"))
    with pytest.raises(GeneratorError, match="not found"):
        load_field(config, 1)


def test_file_without_make_field_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GeneratorError, match="no make_field"):
        load_field(friend_config(tmp_path, "value = 1\n"), 1)
