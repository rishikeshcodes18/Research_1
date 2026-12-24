import numpy as np
from numba import njit

TRUTH_LOW = (0.0, 0.0, 0.0)
TRUTH_HIGH = (50.0, 100.0, 100.0)
HUMIDITY_REFERENCE_DEGREES = 28.0


@njit(cache=True)
def carry_over(shocks: np.ndarray, keep: float) -> np.ndarray:
    values = np.empty(len(shocks))
    previous = 0.0
    for index in range(len(shocks)):
        previous = keep * previous + shocks[index]
        values[index] = previous
    return values


@njit(cache=True)
def water_regions(
    start: np.ndarray,
    fall: np.ndarray,
    level: np.ndarray,
    rise: float,
    watering_rounds: int,
    low: float,
    high: float,
) -> tuple[np.ndarray, np.ndarray]:
    rounds, regions = fall.shape
    moisture = np.empty((rounds, regions))
    started = np.zeros((rounds, regions), dtype=np.bool_)
    current = start.copy()
    left = np.zeros(regions, dtype=np.int64)
    for t in range(rounds):
        for region in range(regions):
            current[region] -= fall[t, region]
            if left[region] > 0:
                started[t, region] = left[region] == watering_rounds
                current[region] += rise
                left[region] -= 1
            current[region] = min(max(current[region], low), high)
            if left[region] == 0 and current[region] < level[region]:
                left[region] = watering_rounds
            moisture[t, region] = current[region]
    return moisture, started


def drifting_series(keep: float, spread: float, count: int, rng: np.random.Generator) -> np.ndarray:
    return carry_over(spread * np.sqrt(1.0 - keep**2) * rng.standard_normal(count), keep)


def make_temperature(config: dict, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(config["rounds"])
    per_day = config["rounds_per_day"]
    regions = len(config["nodes_per_region"])
    region_part = config["region_temperature_spread"] * rng.standard_normal(regions)
    drift = drifting_series(
        config["day_drift_keep"], config["day_drift_spread"], int(t[-1]) // per_day + 1, rng
    )
    angle = 2.0 * np.pi * (t - config["swing_zero_round"]) / per_day
    shared = (
        config["base_temperature"] + config["daily_swing"] * np.sin(angle) + drift[t // per_day]
    )
    return np.clip(shared[:, None] + region_part, TRUTH_LOW[0], TRUTH_HIGH[0])


def make_moisture(
    config: dict, temperature: np.ndarray, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    regions = temperature.shape[1]
    start = rng.uniform(*config["start_moisture"], size=regions)
    spread = config["drying_speed_spread"]
    speed = np.exp(spread * rng.standard_normal(regions) - spread**2 / 2.0)
    level = config["irrigation_level"] + config["irrigation_spread"] * rng.standard_normal(regions)
    heat = (temperature - config["drying_heat_from"]) / config["drying_heat_degrees"]
    fall = speed * (config["drying_base"] + config["drying_heat"] * np.maximum(heat, 0.0))
    return water_regions(
        start,
        fall,
        np.clip(level, *config["irrigation_level_range"]),
        config["irrigation_rise"] / config["irrigation_rounds"],
        config["irrigation_rounds"],
        TRUTH_LOW[1],
        TRUTH_HIGH[1],
    )


def make_humidity(config: dict, temperature: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    shared = drifting_series(
        config["humidity_keep"], config["humidity_spread"], len(temperature), rng
    )
    humidity = (
        config["humidity_at_28_degrees"]
        - config["humidity_per_degree"] * (temperature - HUMIDITY_REFERENCE_DEGREES)
        + shared[:, None]
    )
    return np.clip(humidity, TRUTH_LOW[2], TRUTH_HIGH[2])


def make_sensors(config: dict, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    nodes = sum(config["nodes_per_region"])
    offset = np.array(config["node_offset_spread"]) * rng.standard_normal((nodes, 3))
    noise = np.tile(config["sensor_noise"] * np.array(config["noise_base"]), (nodes, 1))
    bad = rng.choice(nodes, size=round(config["bad_share"] * nodes), replace=False)
    noise[bad] *= config["bad_factor"]
    return offset, noise


def list_irrigations(started: np.ndarray, watering_rounds: int) -> list[dict]:
    return [
        {
            "start_round": int(t) + 1,
            "length": min(watering_rounds, len(started) - int(t)),
            "kind": "irrigation",
            "region": int(region),
        }
        for t, region in np.argwhere(started)
    ]


def make_field(config: dict, seed: int) -> dict:
    rng = np.random.default_rng([seed, 2])
    temperature = make_temperature(config, rng)
    moisture, started = make_moisture(config, temperature, rng)
    humidity = make_humidity(config, temperature, rng)
    offset, noise = make_sensors(config, rng)
    return {
        "truth": np.stack([temperature, moisture, humidity], axis=2).astype(np.float32),
        "node_offset": offset.astype(np.float32),
        "node_noise": noise.astype(np.float32),
        "events": list_irrigations(started, config["irrigation_rounds"]),
    }
