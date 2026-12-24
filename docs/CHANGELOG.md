# Changelog

## m1-40 (2026-12-24)

The baseline matches the paper.

Modules: M1.1, M1.2, M1.3, M1.4, M1.5, M1.6, M1.7. All have a PASS review by Opus.

Tests: `pytest -q`, 103 passed. `ruff check` and `ruff format --check` on wsnsim and tests are clean.

Result of `python -m wsnsim.cli baseline`, with the stand-in weather and the good scenario:

| Metric | Paper | Match median | Off | Check median | Off |
|---|---|---|---|---|---|
| first_dead | 1408 | 1408.5 | 0.0% | 1489.5 | 5.8% |
| half_dead | 3211 | 3096 | 3.6% | 3216 | 0.2% |
| all_dead | 7878 | 7969.5 | 1.2% | 8473 | 7.6% |
| packets_to_bs | 63090 | 66457.5 | 5.3% | 66880.5 | 6.0% |

Known limits:

- The match holds for the stand-in weather only. Run M1.7 again when ../field/generator.py arrives.
- A friend's weather file that fails while loading raises a raw Python error, not GeneratorError (docs/reviews/M1.3.md). Fix this before that file arrives.
- The tolerance is 10%. A try at 5% stopped at 5.34% on packets_to_bs.
- irrigation_spread is close to 0, which the user accepted. region_temperature_spread is close to the top of its range.
- The limits listed under Scope in docs/MILESTONES.md still apply.
