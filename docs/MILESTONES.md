# Milestones

Each milestone is a working slice of the product. Module IDs are `M<milestone>.<module>`.

## Status flow

`todo` → `building` → `built` → Opus review → `done`, or `changes` → `building` → `built` → review again.

- `/build-module <ID>` runs on Opus. A Sonnet subagent writes the code and sets `building`, then `built`. It never sets `done`.
- Opus then reviews in the same run, writes docs/reviews/<ID>.md and sets `done` or `changes`. `/review-module <ID>` reruns a review by hand.
- A module is `done` only with a PASS review by Opus. The next module cannot start before that.
- `/milestone` closes a milestone when all its modules are `done`, and tags the commit `m<k>-<percent>`.
- Status is always the last column. The review gate hook reads it.

## Scope

This folder holds Person A's part: the simulator, the baseline match, the sending rules, the GA and the final runs. The friend builds the real weather function, LEACH, DEEC and the heat maps in ../field/.

Known limits, accepted for this version:

- No packet is ever lost on the radio.
- Only the radio uses battery. Sensing, waiting and computing are free, as in the paper.
- The base station knows every node's exact battery level when it picks cluster heads, as in the paper.
- The weather is simulated.
- Nodes never move, and there is one base station in the centre.
- One packet from a cluster head can hold any number of readings, as in the paper.

Sizes are rough guesses. S: 20 to 40 minutes, 30k to 60k tokens. M: 1 to 2 hours, 60k to 150k tokens. L: 2 to 4 hours, 150k to 300k tokens. An Opus review adds about a third more tokens.

---

## M1 (40%): The baseline matches the paper

| ID | Module | Files | Needs | Check | Size | Status |
|---|---|---|---|---|---|---|
| M1.1 | Setup and config | requirements.txt, pytest.ini, wsnsim/settings.py, wsnsim/errors.py, wsnsim/cli.py | none | `python -m wsnsim.cli check` prints the loaded settings. An unknown key, a negative battery or overlapping seed lists are refused with a message that names the key. | S | done |
| M1.2 | Regions and node placement | wsnsim/network.py | M1.1 | Match field: 10, 6 and 36 nodes in each outer, middle and inner region, all inside their region, 56.4 J in total. Main field: 400 nodes, 225.6 J. | S | done |
| M1.3 | Weather loader and stand-in weather | wsnsim/field.py, wsnsim/stand_in_field.py | M1.1 | The same seed gives identical arrays. A wrong shape from make_field raises FieldFormatError with both shapes in the message. | S | done |
| M1.4 | Energy costs and cluster head choice | wsnsim/energy.py, wsnsim/heads.py | M1.2 | The four test values in network.md hold. All nine class pairs give the priority in the table, and a tie goes to the nearer node. | M | done |
| M1.5 | Round loop with the paper's sending rule | wsnsim/sending.py, wsnsim/routing.py, wsnsim/engine.py | M1.3, M1.4 | Energy spent plus energy left equals the starting total within 1e-9 J. A 0.3 J node that sends every round dies by round 1500. | L | done |
| M1.6 | Metrics and saved results | wsnsim/metrics.py, wsnsim/results.py | M1.5 | A hand-made field with known deaths and readings gives the expected first, half and all dead, covered rounds, caught events and errors. | M | done |
| M1.7 | Baseline match with Optuna | wsnsim/match_baseline.py, wsnsim/cli.py, config.yaml | M1.6 | The medians over the 20 match seeds are within 10% of 1408, 3211, 7878 and 63090. | M | done |

Done when: `python -m wsnsim.cli baseline` shows all four medians within 10%, and docs/reports/baseline.md also lists the medians and ranges on the 40 check seeds.
Demo: the paper's four numbers next to ours, from one command.

M1.1 pins these versions. They install together on Windows with Python 3.12 to 3.15 (checked on 2026-12-24): numpy 2.5.5, numba 0.68.1, scipy 1.18.1, optuna 5.1.0, deap 1.4.4, pydantic 2.14.4, pyyaml 6.0.5, pytest 9.2.0, ruff 0.17.8. pytest.ini sets `pythonpath = .`, so tests can import wsnsim.

M1.5 needs two design docs: engine.md and sending.md. It builds only the regions router. The others come in M2.1.

Prepare before M1.7: the friend's `make_field` in ../field/generator.py, in the format of docs/design/field.md. If it is late, keep `field.source: stand_in` and go on. Run M1.7 again when it arrives.

## M2 (70%): The sending rules work at 200 m

| ID | Module | Files | Needs | Check | Size | Status |
|---|---|---|---|---|---|---|
| M2.1 | Routing switch and plug-in template | wsnsim/routing.py, wsnsim/plugin_template.py, wsnsim/engine.py | M1.7 | With the paper's sending rule and always forwarding, averaged over the 20 test seeds: the direct router covers the match field for more rounds than the regions router, and the main field for fewer. | M | done |
| M2.2 | Plain sending rule | wsnsim/sending.py | M2.1 | With the paper's settings it makes the same decision as the paper's rule for every node and round. A limit that stays crossed is sent once. | S | done |
| M2.3 | Hesitant sending rule | wsnsim/hesitation.py, wsnsim/sending.py, wsnsim/engine.py | M2.2 | With the noise estimate forced to 0 it makes the same decision as the plain rule with window 1, for every node and round. A sensor with 6 times the noise gets a longer window than a good one. `run_blocks` takes the sending rule as an argument, and a short run works with the paper's, plain and hesitant rules. | M | done |
| M2.4 | Parallel runs | wsnsim/experiments.py | M2.3 | The same list of runs gives identical rows in runs.csv with 1 process and with 8. | M | done |
| M2.5 | Hesitation check | wsnsim/tune_rules.py, wsnsim/compare_rules.py, wsnsim/cli.py | M2.4 | docs/reports/hesitation_check.md compares both rules, tuned with the same number of trials, and the paper's protocol on the 20 test seeds in all four scenarios. | M | done |
| M2.6 | Algorithm menu | wsnsim/menu.py, wsnsim/cli.py | M2.1 | `python -m wsnsim.cli menu` runs regions, direct, leach or deec alone, or all four one by one, and prints one results table. All four use the same seeds. An invalid choice asks again. 0 exits. | S | done |

Done when: `python -m wsnsim.cli compare` rebuilds docs/reports/hesitation_check.md, whatever the result says about hesitation.
Demo: how long the main field stays covered under the paper's, the plain and the hesitant rule.

Prepare before M3.1: show docs/reports/hesitation_check.md to the professor and agree on what the paper claims.

## M3 (100%): Tuned results

| ID | Module | Files | Needs | Check | Size | Status |
|---|---|---|---|---|---|---|
| M3.1 | GA tuner | wsnsim/ga.py, wsnsim/cli.py | M2.5 | The best score never drops between generations. A setting that breaks a limit never beats one that holds them all. The same GA seed gives the same winner. | L | done |
| M3.2 | Final runs | wsnsim/final_runs.py, wsnsim/cli.py | M3.1 | runs.csv holds all 20 test seeds for every row of the final table in both scenarios, or the command names the rows that wait for the friend's routers. | M | done |
| M3.3 | Export for heat maps and tables | wsnsim/export.py, wsnsim/cli.py | M3.2 | Starting from an empty results folder, `python -m wsnsim.cli final` rebuilds docs/reports/final_tables.md and every heat map file. | S | done |

Done when: one command rebuilds every final table, and the report says for each row whether all limits hold on the test seeds.
Demo: the final table, and one heat map made from an exported file.

Prepare before M3.2: the friend's `leach_router` and `deec_router` in ../field/routers.py, copied from wsnsim/plugin_template.py.

---

16 modules. Rough guess for all of them: 14 to 27 hours of building and 1.2 to 2.8 million tokens, reviews included.
