# Field

Config: `field`, `scenarios`, `seeds`. Files: field.py, stand_in_field.py.

## Time

1 round = 15 minutes. 96 rounds = 1 day. Rounds count from 1. Round 1 is midnight.

## make_field

`make_field(config, seed)` describes the weather and the sensors of one field. `config` is a plain dict: the `field` section, plus `nodes_per_region` (9 counts, already multiplied), `rounds`, `bad_share` and `bad_factor`.

It returns a dict:

| Key | Shape | Meaning |
|---|---|---|
| truth | rounds, 9, 3 | True value in each region |
| node_offset | nodes, 3 | Fixed difference between a node's spot and its region |
| node_noise | nodes, 3 | Standard deviation of the node's sensor noise |
| events | list | Dicts with start_round, length, kind and region. For figures only |

- Last axis: 0 temperature in °C, 1 soil moisture in %, 2 air humidity in %.
- Arrays are float32. Node order is the one in network.md.
- The same config and seed always give identical arrays.

## Loading it

- `field.source: stand_in` uses stand_in_field.py. `field.source: friend` loads `make_field` from `field.generator_path` by file path.
- The loader checks every key, shape and range: truth within 0 to 50, 0 to 100 and 0 to 100, node_noise at least 0, all numbers finite.
- A failed check raises FieldFormatError. Example: `truth has shape (8000, 8, 3), expected (8000, 9, 3)`.

## Stand-in weather

z is a fresh standard normal draw. t counts rounds from 0.

- Day drift: 0.7 · yesterday's drift + 2 · sqrt(0.51) · z, starting from 0. One value per day, the same for all regions.
- Temperature = base_temperature + region_temperature_spread · z(region) + daily_swing · sin(2π(t − 36) / 96) + day drift.
- Moisture starts uniform between 45 and 70. Each round it falls by dry_speed · (0.05 + 0.02 · max(0, (temperature − 25) / 10)).
- dry_speed = exp(0.3 · z − 0.045), one per region.
- Each region has its own watering level: irrigation_level + irrigation_spread · z, clipped to 3 to 29.5. When moisture drops below it, moisture rises by 37 / 8 in each of the next 8 rounds.
- Humidity = 65 − 2.2 · (temperature − 28) + h. h = 0.97 · h + 3 · sqrt(1 − 0.97²) · z each round, the same for all regions.
- Clip temperature to 0 to 50, moisture and humidity to 0 to 100.
- node_offset: standard deviation 1 °C, 3% and 1.5%.
- node_noise: sensor_noise · (0.5 °C, 1.5%, 1.5%). A random share of nodes, `bad_share`, gets this times `bad_factor`.

Regions must differ from each other. In an early test without any difference, the baseline's first node died about 45% too late. The M1.7 match gets this from temperature: region_temperature_spread is 4.73 and irrigation_spread is close to 0, so all regions have nearly the same watering level. The user accepted this on 2026-12-24.

## Readings

- Reading = truth of the node's region + node_offset + node_noise · z, with a new z for every node, quantity and round. Readings are not clipped.
- Sending rules, cluster heads and the BS use readings only.
- A node's true value = truth + node_offset. Only metrics may use it.

## Seeds

- One generator per purpose: `default_rng([seed, k])` with k = 1 for node placement and first timers, 2 for weather, 3 for sensor noise, 4 for routing.
- Draw sensor noise and routing numbers for every node in every round, dead or alive. Then every protocol sees the same field for the same seed.
- Draw them in blocks of `engine.block_rounds` rounds and pass the arrays to Numba.
- Seed lists: `match`, `tuning`, `test`, `check`. The settings model refuses lists that overlap.

## Scenarios

| Name | Share of bad sensors | Their noise |
|---|---|---|
| good | 0% | normal |
| some_noisy | 30% | 3 times |
| many_noisy | 50% | 4 times |
| few_very_noisy | 30% | 6 times |

The baseline match uses `good`. Tuning uses `some_noisy`. All four are first guesses.
