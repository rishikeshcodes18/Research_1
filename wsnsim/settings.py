from itertools import combinations
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    model_validator,
)

from wsnsim.errors import ConfigError

Share = Annotated[float, Field(ge=0, le=1)]
FloatPair = tuple[float, float]
IntPair = tuple[int, int]
Limits = tuple[NonNegativeFloat, NonNegativeFloat, NonNegativeFloat]
Spreads = tuple[NonNegativeFloat, NonNegativeFloat, NonNegativeFloat]


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class HeadThresholds(Section):
    near_max: PositiveFloat
    far_min: PositiveFloat
    low_max: NonNegativeFloat
    high_min: NonNegativeFloat


class Reported(Section):
    first_dead: PositiveInt
    half_dead: PositiveInt
    all_dead: PositiveInt
    packets_to_bs: PositiveInt


class Paper(Section):
    packet_bits: PositiveInt
    e_elec: PositiveFloat
    e_fs: PositiveFloat
    e_amp: PositiveFloat
    e_da: PositiveFloat
    battery_joules: tuple[PositiveFloat, PositiveFloat, PositiveFloat]
    nodes_per_region: Annotated[tuple[PositiveInt, ...], Field(min_length=9, max_length=9)]
    rigid_temperature: float
    rigid_moisture: float
    rigid_humidity: float
    mild_limits: Limits
    timer_rounds: PositiveInt
    outer_heads: HeadThresholds
    middle_heads: HeadThresholds
    reported: Reported


class FieldSize(Section):
    side: PositiveFloat
    node_multiplier: PositiveInt
    max_rounds: PositiveInt


class Network(Section):
    match_field: FieldSize
    main_field: FieldSize
    sensing_range: tuple[PositiveFloat, PositiveFloat, PositiveFloat]
    coverage_grid: PositiveInt
    covered_share: Share


class Weather(Section):
    source: Literal["stand_in", "friend"]
    generator_path: Path
    base_temperature: float
    daily_swing: NonNegativeFloat
    irrigation_level: NonNegativeFloat
    region_temperature_spread: NonNegativeFloat
    irrigation_spread: NonNegativeFloat
    sensor_noise: NonNegativeFloat
    rounds_per_day: PositiveInt
    swing_zero_round: NonNegativeInt
    day_drift_keep: Share
    day_drift_spread: NonNegativeFloat
    humidity_at_28_degrees: NonNegativeFloat
    humidity_per_degree: NonNegativeFloat
    humidity_keep: Share
    humidity_spread: NonNegativeFloat
    start_moisture: FloatPair
    drying_base: NonNegativeFloat
    drying_heat: NonNegativeFloat
    drying_heat_from: float
    drying_heat_degrees: PositiveFloat
    drying_speed_spread: NonNegativeFloat
    irrigation_rise: NonNegativeFloat
    irrigation_rounds: PositiveInt
    irrigation_level_range: FloatPair
    node_offset_spread: Spreads
    noise_base: Spreads


class Scenario(Section):
    bad_share: Share
    bad_factor: NonNegativeFloat


class Scenarios(Section):
    good: Scenario
    some_noisy: Scenario
    many_noisy: Scenario
    few_very_noisy: Scenario


class PlainRule(Section):
    mild_limits: Limits
    timer_rounds: PositiveInt
    window: PositiveInt


class HesitantRule(Section):
    mild_limits: Limits
    timer_rounds: PositiveInt
    noise_factor: NonNegativeFloat
    max_window: PositiveInt


class Sending(Section):
    reading_memory: PositiveInt
    noise_warmup_rounds: NonNegativeInt
    noise_weight: Share
    plain: PlainRule
    hesitant: HesitantRule


class Engine(Section):
    block_rounds: PositiveInt
    plugin_path: Path


class Routing(Section):
    leach_head_share: Share
    deec_head_share: Share


class LimitSettings(Section):
    caught_share: Share
    caught_within_rounds: NonNegativeInt
    normal_rounds_before_event: NonNegativeInt
    max_error: Limits
    tuning_caught_share: Share
    tuning_max_error: Limits


class SeedRange(Section):
    first: NonNegativeInt
    count: PositiveInt

    def values(self) -> range:
        return range(self.first, self.first + self.count)


class Seeds(Section):
    match: SeedRange
    tuning: SeedRange
    test: SeedRange
    check: SeedRange

    @model_validator(mode="after")
    def lists_do_not_overlap(self) -> Self:
        for first, second in combinations(type(self).model_fields, 2):
            a, b = getattr(self, first).values(), getattr(self, second).values()
            if a.start < b.stop and b.start < a.stop:
                raise ValueError(f"seeds.{first} and seeds.{second} overlap")
        return self


class MatchRanges(Section):
    base_temperature: FloatPair
    daily_swing: FloatPair
    irrigation_level: FloatPair
    region_temperature_spread: FloatPair
    irrigation_spread: FloatPair
    sensor_noise: FloatPair


class MatchBaseline(Section):
    trials: PositiveInt
    sampler_seed: NonNegativeInt
    tolerance: PositiveFloat
    ranges: MatchRanges


class TuningRanges(Section):
    mild_temperature: FloatPair
    mild_moisture: FloatPair
    mild_humidity: FloatPair
    timer_rounds: IntPair
    window: IntPair
    noise_factor: FloatPair
    max_window: IntPair


class GeneticAlgorithm(Section):
    population: PositiveInt
    generations: PositiveInt
    tournament: PositiveInt
    crossover_chance: Share
    blend_alpha: NonNegativeFloat
    mutation_chance: Share
    mutation_step: PositiveFloat
    kept_best: PositiveInt
    seed: NonNegativeInt

    @model_validator(mode="after")
    def kept_best_leaves_room_for_children(self) -> Self:
        if self.kept_best >= self.population:
            raise ValueError("kept_best must be below population")
        return self


class Tuning(Section):
    processes: PositiveInt
    compare_trials: PositiveInt
    exchange_after: PositiveInt
    sampler_seed: NonNegativeInt
    ranges: TuningRanges
    ga: GeneticAlgorithm

    @model_validator(mode="after")
    def exchange_comes_before_the_last_trial(self) -> Self:
        if self.exchange_after >= self.compare_trials:
            raise ValueError("exchange_after must be below compare_trials")
        return self


class Output(Section):
    results_folder: Path
    reports_folder: Path


class Settings(Section):
    paper: Paper
    network: Network
    field: Weather
    scenarios: Scenarios
    sending: Sending
    engine: Engine
    routing: Routing
    limits: LimitSettings
    seeds: Seeds
    match_baseline: MatchBaseline
    tuning: Tuning
    output: Output


def describe_errors(error: ValidationError) -> str:
    lines = []
    for item in error.errors():
        key = ".".join(str(part) for part in item["loc"]) or "config"
        lines.append(f"{key}: {item['msg']}")
    return "\n".join(lines)


def load_settings(path: Path) -> Settings:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    try:
        return Settings.model_validate(data)
    except ValidationError as error:
        raise ConfigError(f"{path} is not valid:\n{describe_errors(error)}") from error
