import numpy as np
from numba import njit

TRUTH_LOW = (0.0, 0.0, 0.0)
TRUTH_HIGH = (50.0, 100.0, 100.0)
HUMIDITY_REFERENCE_DEGREES = 28.0
WEATHER_STREAM = 2
CHANNELS = 3


@njit(cache=True)
def ar1_series(shocks: np.ndarray, keep: float) -> np.ndarray:
    values = np.empty(len(shocks), dtype=np.float64)
    previous = 0.0
    for index in range(len(shocks)):
        previous = keep * previous + shocks[index]
        values[index] = previous
    return values


@njit(cache=True)
def simulate_irrigation(
    initial_moisture: np.ndarray,
    drying_fall: np.ndarray,
    thresholds: np.ndarray,
    step_rise: float,
    watering_rounds: int,
    low: float,
    high: float,
) -> tuple[np.ndarray, np.ndarray]:
    rounds, regions = drying_fall.shape
    moisture = np.empty((rounds, regions), dtype=np.float64)
    started = np.zeros((rounds, regions), dtype=np.bool_)
    current = initial_moisture.copy()
    rounds_left = np.zeros(regions, dtype=np.int64)
    for t in range(rounds):
        for region in range(regions):
            current[region] -= drying_fall[t, region]
            if rounds_left[region] > 0:
                started[t, region] = rounds_left[region] == watering_rounds
                current[region] += step_rise
                rounds_left[region] -= 1
            current[region] = min(max(current[region], low), high)
            if rounds_left[region] == 0 and current[region] < thresholds[region]:
                rounds_left[region] = watering_rounds
            moisture[t, region] = current[region]
    return moisture, started


def correlated_noise(
    keep: float, spread: float, count: int, rng: np.random.Generator
) -> np.ndarray:
    innovation_scale = spread * np.sqrt(1.0 - keep**2)
    return ar1_series(innovation_scale * rng.standard_normal(count), keep)


def generate_temperature(config: dict, rng: np.random.Generator) -> np.ndarray:
    rounds = config["rounds"]
    per_day = config["rounds_per_day"]
    regions = len(config["nodes_per_region"])
    t = np.arange(rounds)
    region_offsets = config["region_temperature_spread"] * rng.standard_normal(regions)
    day_count = (rounds - 1) // per_day + 1
    day_drift = correlated_noise(
        config["day_drift_keep"], config["day_drift_spread"], day_count, rng
    )
    phase = 2.0 * np.pi * (t - config["swing_zero_round"]) / per_day
    daily_base = (
        config["base_temperature"] + config["daily_swing"] * np.sin(phase) + day_drift[t // per_day]
    )
    temperature = daily_base[:, None] + region_offsets
    return np.clip(temperature, TRUTH_LOW[0], TRUTH_HIGH[0])


def generate_moisture(
    config: dict, temperature: np.ndarray, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    regions = temperature.shape[1]
    initial = rng.uniform(*config["start_moisture"], size=regions)
    drying_spread = config["drying_speed_spread"]
    speed = np.exp(drying_spread * rng.standard_normal(regions) - drying_spread**2 / 2.0)
    raw_thresholds = config["irrigation_level"] + config["irrigation_spread"] * rng.standard_normal(
        regions
    )
    thresholds = np.clip(raw_thresholds, *config["irrigation_level_range"])
    heat_excess = np.maximum(
        (temperature - config["drying_heat_from"]) / config["drying_heat_degrees"], 0.0
    )
    drying_fall = speed * (config["drying_base"] + config["drying_heat"] * heat_excess)
    watering_rounds = config["irrigation_rounds"]
    return simulate_irrigation(
        initial,
        drying_fall,
        thresholds,
        config["irrigation_rise"] / watering_rounds,
        watering_rounds,
        TRUTH_LOW[1],
        TRUTH_HIGH[1],
    )


def generate_humidity(
    config: dict, temperature: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    shared_drift = correlated_noise(
        config["humidity_keep"], config["humidity_spread"], len(temperature), rng
    )
    humidity = (
        config["humidity_at_28_degrees"]
        - config["humidity_per_degree"] * (temperature - HUMIDITY_REFERENCE_DEGREES)
        + shared_drift[:, None]
    )
    return np.clip(humidity, TRUTH_LOW[2], TRUTH_HIGH[2])


def generate_sensors(config: dict, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    node_count = sum(config["nodes_per_region"])
    offset_spread = np.array(config["node_offset_spread"], dtype=np.float64)
    node_offset = offset_spread * rng.standard_normal((node_count, CHANNELS))
    base_noise = config["sensor_noise"] * np.array(config["noise_base"], dtype=np.float64)
    node_noise = np.tile(base_noise, (node_count, 1))
    degraded_count = round(config["bad_share"] * node_count)
    degraded_nodes = rng.choice(node_count, size=degraded_count, replace=False)
    node_noise[degraded_nodes] *= config["bad_factor"]
    return node_offset, node_noise


def build_events(started: np.ndarray, watering_rounds: int) -> list[dict]:
    total_rounds = len(started)
    return [
        {
            "start_round": int(t) + 1,
            "length": min(watering_rounds, total_rounds - int(t)),
            "kind": "irrigation",
            "region": int(region),
        }
        for t, region in np.argwhere(started)
    ]


def make_field(config: dict, seed: int) -> dict:
    rng = np.random.default_rng([seed, WEATHER_STREAM])
    temperature = generate_temperature(config, rng)
    moisture, started = generate_moisture(config, temperature, rng)
    humidity = generate_humidity(config, temperature, rng)
    node_offset, node_noise = generate_sensors(config, rng)
    return {
        "truth": np.stack((temperature, moisture, humidity), axis=2).astype(np.float32),
        "node_offset": node_offset.astype(np.float32),
        "node_noise": node_noise.astype(np.float32),
        "events": build_events(started, config["irrigation_rounds"]),
    }
