# WSN Sim

Python simulator of a farm sensor network. It reproduces Maurya & Jain (2016), then tests a hesitant fuzzy sending rule tuned by a genetic algorithm.

## Current milestone
m1-40. Modules, checks and status: docs/MILESTONES.md.

## Workflow
- The main chat always runs on Opus. It plans, hands off and reviews. It never writes code itself.
- All code (wsnsim/, tests/, config.yaml) is written by a subagent on Sonnet, also for small fixes outside a module.
- One module per request: `/build-module <ID>`. Opus spawns the subagent, then reviews the code as soon as it is done.
- Review found problems: a new subagent fixes them and Opus reviews again. After two CHANGES verdicts in one request, stop and ask.
- After every PASS, Opus adds the module's results and build issues to docs/reports/report.md.
- No next module until the review says PASS. `/review-module <ID>` reruns a review by hand.
- A hook blocks code edits while a module waits for review.
- Run `/clear` after each module. Close a milestone with `/milestone`.

## Read before working
Read only the doc for the area you are changing.
- Regions, nodes, energy, cluster heads, the paper's values: docs/design/network.md
- Weather format, stand-in weather, seeds: docs/design/field.md
- Sending rules and hesitation: docs/design/sending.md
- Round loop, forwarding, routing switch, plug-ins: docs/design/engine.md
- Metrics, baseline match, tuning, final runs, result files: docs/design/experiments.md

## Hard rules
1. The `paper` section of config.yaml is never tuned or edited. Baseline matching changes only the `field` section.
2. Cluster heads pay for every packet they receive. The distance value falls with distance, as in Fig. 5. The paper's printed Eq. (1) and distance formula get these wrong.
3. The baseline forwards only when the cluster head's own reading triggers. Every other protocol forwards everything it receives.
4. Nodes see only noisy readings. True field values are for metrics only.
5. Same seed, same weather, node positions and sensor noise for every protocol. Pass a `numpy.random.Generator` in. No global random state.
6. Tuning seeds and test seeds never overlap. Both sending rules get the same number of tuning runs.
7. A setting that catches under 95% of events or breaks an error limit can never win.
8. "All nodes dead" is reported, never optimised.
9. Numbers for other protocols come from our own runs, never from the paper.
10. Change nothing outside this folder. The friend's code in ../field/ is loaded, never edited.

## Code style
- No comments. No docstrings. Names must explain the code.
- Tunable values (thresholds, limits, seeds, paths, weather) live only in config.yaml.
- No new dependency without asking. Pin versions.
- Python 3.12 or newer. Type hints on every function.
- Pydantic v2 models for config.yaml, loaded weather and saved results.
- Loops over rounds and nodes are Numba `@njit(cache=True)` functions. They take only arrays and numbers.
- Plain functions, no classes except Pydantic models and errors. Functions under 50 lines, files under 300.
- `logging.getLogger(__name__)`. `print` only in cli.py. `pathlib.Path` for every path.
- Load config only in cli.py and pass it in. Custom exceptions live in errors.py and are caught only in cli.py.
- Parallel work uses processes. Worker functions sit at module top level, and cli.py has a main guard (Windows).
- One test file per module, `tests/test_<module>.py`, with small fields and few rounds.

## Commands (PowerShell)
```
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest tests/test_<module>.py -x -q      after each change
ruff check <file>; ruff format <file>    changed files only
pytest -q                                full suite, only in /milestone
python -m wsnsim.cli check               show the loaded settings
python -m wsnsim.cli baseline            our numbers next to the paper's
python -m wsnsim.cli compare             plain rule against hesitant rule
python -m wsnsim.cli tune                GA tuning
python -m wsnsim.cli final               every final table
```
Use PowerShell syntax only. Use the built-in file search tools, not shell grep.
Run only the changed module's test file. The full suite runs only in /milestone.

## Directory map
```
config.yaml      every tunable value
wsnsim/          simulator code, one file per job
tests/           one test file per module
docs/design/     decisions, formulas, data formats
docs/reviews/    Opus review reports
results/         saved runs, not in git
../field/        friend's weather function and plug-ins
```

## Do not read
- .venv/, results/, __pycache__/
- docs/reviews/ of other modules

## Skills
- karpathy-guidelines: every code change.
- build-module, review-module, milestone: see Workflow.
- unslop: run /unslop on README, reports and docs.
