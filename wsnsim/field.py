import importlib.util
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, ValidationError

from wsnsim import stand_in_field
from wsnsim.errors import FieldFormatError, GeneratorError
from wsnsim.settings import FieldSize, Paper, Scenario, Weather, describe_errors

GENERATOR_MODULE = "wsnsim_friend_generator"


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start_round: PositiveInt
    length: PositiveInt
    kind: str
    region: int = Field(ge=0, le=8)


class FieldData(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid", frozen=True)

    truth: np.ndarray
    node_offset: np.ndarray
    node_noise: np.ndarray
    events: list[Event]


def build_field_config(
    weather: Weather, paper: Paper, field_size: FieldSize, scenario: Scenario
) -> dict:
    return weather.model_dump(mode="json") | {
        "nodes_per_region": [n * field_size.node_multiplier for n in paper.nodes_per_region],
        "rounds": field_size.max_rounds,
        "bad_share": scenario.bad_share,
        "bad_factor": scenario.bad_factor,
    }


def load_generator(path: Path) -> Callable[[dict, int], dict]:
    if not path.is_file():
        raise GeneratorError(f"generator file not found: {path.resolve()}")
    spec = importlib.util.spec_from_file_location(GENERATOR_MODULE, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[GENERATOR_MODULE] = module
    writes_bytecode = not sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = not writes_bytecode
    if not callable(getattr(module, "make_field", None)):
        raise GeneratorError(f"no make_field function in {path.resolve()}")
    return module.make_field


def check_array(
    name: str, value: object, shape: tuple[int, ...], low: object, high: object
) -> None:
    if not isinstance(value, np.ndarray):
        raise FieldFormatError(f"{name} is {type(value).__name__}, expected a numpy array")
    if value.shape != shape:
        raise FieldFormatError(f"{name} has shape {value.shape}, expected {shape}")
    if value.dtype != np.float32:
        raise FieldFormatError(f"{name} has dtype {value.dtype}, expected float32")
    if not np.all(np.isfinite(value)):
        raise FieldFormatError(f"{name} has values that are not finite")
    if np.any(value < np.array(low)) or np.any(value > np.array(high)):
        raise FieldFormatError(f"{name} is out of range, expected {low} to {high}")


def check_field(result: object, config: dict) -> FieldData:
    if not isinstance(result, dict):
        raise FieldFormatError(f"make_field returned {type(result).__name__}, expected a dict")
    missing = [key for key in FieldData.model_fields if key not in result]
    if missing:
        raise FieldFormatError(f"make_field result is missing: {', '.join(missing)}")
    truth_shape = (config["rounds"], len(config["nodes_per_region"]), 3)
    node_shape = (sum(config["nodes_per_region"]), 3)
    low, high = stand_in_field.TRUTH_LOW, stand_in_field.TRUTH_HIGH
    check_array("truth", result["truth"], truth_shape, low, high)
    check_array("node_offset", result["node_offset"], node_shape, -np.inf, np.inf)
    check_array("node_noise", result["node_noise"], node_shape, 0.0, np.inf)
    try:
        return FieldData.model_validate(result)
    except ValidationError as error:
        raise FieldFormatError(f"make_field result:\n{describe_errors(error)}") from error


def load_field(config: dict, seed: int) -> FieldData:
    if config["source"] == "friend":
        make_field = load_generator(Path(config["generator_path"]))
    else:
        make_field = stand_in_field.make_field
    return check_field(make_field(config, seed), config)
