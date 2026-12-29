# Experiments

Config: `limits`, `seeds`, `match_baseline`, `tuning`, `scenarios`, `output`. Files: metrics.py, results.py, match_baseline.py, experiments.py, tune_rules.py, compare_rules.py, ga.py, final_runs.py, export.py.

## Metrics of one run

| Name | Definition |
|---|---|
| first_dead, half_dead, all_dead | Round of the first death, of death number ceil(n / 2), and of the last death. Also for each node type |
| packets_to_bs | Packets that reach the BS |
| covered_rounds | See below. The headline number |
| caught_share | Events caught divided by events counted |
| error_temperature, error_moisture, error_humidity | Root mean square of BS record minus true value, over all living nodes and rounds |
| send_rate | Sent packets divided by living node-rounds, counting only a node's own sending decisions |

- covered_rounds: put a grid of 50 × 50 cells on the field. A cell's end is the latest death round among the nodes whose sensing range reaches the cell centre, or 0. Sort all cell ends. covered_rounds is the one at index floor(0.10 · 2500), counting from 0.
- Event: a node's true value crosses a rigid limit after at least 8 rounds without crossing.
- Caught: in the event's first round or the 4 rounds after it, the BS's record for that node says crossed. An event is not counted when the node dies before that is decided.

## Score for tuning

- Average the metrics over the tuning seeds first.
- All limits hold: score = covered_rounds.
- Any limit broken: score = −(20 · missing caught share + extra °C + extra moisture / 2 + extra humidity / 2). It is always below 0, so it never beats a setting that holds every limit.
- Tuning uses the slightly stricter `tuning_caught_share` and `tuning_max_error`, so the winner has some room on new seeds.
- all_dead is never part of a score.

## Baseline match, `baseline`

- Match field, regions router, paper rule, own_trigger forwarding, scenario `good`.
- Optuna with TPESampler(multivariate=True) and a fixed seed tunes the six weather values in `match_baseline.ranges`. The first trial uses the values already in config.yaml.
- For first_dead, half_dead, all_dead and packets_to_bs, take the median over the 20 match seeds and divide by the paper's value. Loss = largest deviation + 0.1 · sum of the four deviations.
- Pass: all four deviations are at most 10%.
- `baseline --tune` runs Optuna and prints the best six values. Put them into the `field` section of config.yaml. `baseline` alone runs the match and check seeds with the values in config.yaml and writes the report.
- Report the medians and ranges on the 40 check seeds too. first_dead and all_dead may be off by up to about 20% there, because each depends on a single node.
- A throwaway test of this design reached 9.2%, so expect a close result.
- No pass after all trials: stop and show the user the best result. Check the receiving cost, the order of cluster head choice and the timer start first. Never change the `paper` section, the tolerance or the list of tuned values without asking.

## Hesitation check, `compare`

- Main field, regions router. Plain and hesitant use always forwarding. The paper's protocol uses own_trigger forwarding.
- Tune the plain and the hesitant rule with the same number of Optuna trials on the tuning seeds, scenario `some_noisy`. Both searches start from the mild limits and timer of both rules in config.yaml.
- After `exchange_after` trials each search also gets the other's best mild limits and timer (plain with window 1 and its own best window). Enqueued points count toward the trials.
- Run both winners and the paper's protocol on the 20 test seeds in all four scenarios.
- The report shows covered_rounds, first_dead, caught_share, the three errors and send_rate, each as mean and standard deviation. Add a Wilcoxon signed-rank test on covered_rounds, plain against hesitant.
- State the result as it is, also when hesitation does not help. The user shows it to the professor, who decides what the paper claims.

## GA, `tune`

- DEAP. Run it once for each rule with the same population, generations and tuning seeds.
- Tournament selection, blend crossover, Gaussian mutation with a step of `mutation_step` times each range. Clip to the range. Round timer, window and max_window to whole numbers.
- The best `kept_best` settings move on unchanged, so the best score never drops.
- Save best and mean score per generation, for the convergence plot.
- Write both winners to docs/reports/ga.md. Put them into `sending.plain` and `sending.hesitant` in config.yaml. `final` reads them from there.

## Final runs, `final`

Main field, 20 test seeds, scenarios `some_noisy` and `good`.

| Router | Sending rule | Forwarding | Shows |
|---|---|---|---|
| leach, deec | every_round | always | the published protocols |
| leach, deec | hesitant | always | whether our routing is any better |
| regions | paper | own_trigger | the paper's protocol |
| regions | paper | always | the effect of forwarding alone |
| direct | hesitant | always | whether cluster heads are worth having |
| regions | plain | always | the effect of tuning without hesitation |
| regions | hesitant | always | our protocol |

The friend's routers missing: run the rest and name the missing rows. Never fill them with the paper's numbers.

## Files

- results/<experiment>/runs.csv: one row per run with experiment, router, sending_rule, forwarding, scenario, side, seed, capped and every metric.
- results/<experiment>/nodes_<router>_<rule>_<forwarding>_<scenario>_<seed>.npz: x, y, node_type, sensing_range, death_round, cell_end (50 × 50). The friend's heat maps read these.
- docs/reports/baseline.md, hesitation_check.md, ga.md and final_tables.md: small tables, kept in git.
