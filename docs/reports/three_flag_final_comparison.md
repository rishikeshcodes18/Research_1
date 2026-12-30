# Three-Flag Sending Fix: Verification and Final Comparison

Date: 2026-12-30  
Branch: `main` (base commit `8259183`)  
Evaluation seeds: `3001` to `3040` (40 seeds, disjoint from tuning seeds `101` to `112`)  
Field: `main_field` (200 m, 400 nodes, 225.6 J total), `field.source: friend` (`field/generator.py`)

## A. Implementation Summary

### What Changed
Replaced the single shared event-crossing flag per node in `wsnsim/sending.py` with three independent flags — one per environmental quantity (`0` = temperature, `1` = soil moisture, `2` = air humidity):

- `wsnsim/sending.py`:
  - `new_send_memory`: changed `crossed_flags` allocation from `np.zeros(nodes, dtype=np.bool_)` to `np.zeros((nodes, 3), dtype=np.bool_)`.
  - `decide_sends`: allocates a reusable `crossed = np.empty(3, dtype=np.bool_)` buffer outside the node loop, computes `crossed[0]`, `crossed[1]`, `crossed[2]` independently against the rigid limits (`>= 35.0`, `<= 30.0`, `<= 30.0`), checks `crossed[0] or crossed[1] or crossed[2]` when `repeat_while_crossed` is `True` (`paper` / `every_round`), or `any(crossed[q] != crossed_flags[node, q])` when `False` (`plain` / `hesitant`), and updates all three flags on send.
- `tests/test_sending.py`:
  - Added regression tests covering overlapping crossings (both `plain` and `hesitant`), independent flag reset without clearing other flags (both `plain` and `hesitant`), independent single-quantity triggers, repeat suppression, and clean repeatable initialization of `(nodes, 3)` `crossed_flags`.

No routing algorithms (`LEACH`, `DEEC`, `regions`, `direct`), `config.yaml`, `requirements.txt`, or existing reports were modified.

### Why the Old Shared Flag Masked Events
With one combined boolean flag, whenever soil moisture stayed below `30%` (irrigation triggers around `18.7%`), `crossed_flags[node]` remained `True`. A subsequent temperature crossing (`>= 35 °C`) or humidity crossing (`<= 30%`) left the combined boolean unchanged (`True == True`), suppressing the limit trigger for the new event. With three independent flags, each quantity detects both onset (`False -> True`) and recovery (`True -> False`) independently, matching `wsnsim/metrics.py` (`tally_block`), which already tracks events per quantity `q in range(3)`.

## B. Verification

- **Numba cache cleared** (`wsnsim/__pycache__`) before testing so callers recompiled against the updated `sending.py`.
- **Targeted tests:** `pytest tests/test_sending.py tests/test_hesitation.py tests/test_engine.py -q` → **59 passed** in `16.84s`.
- **Full test suite:** `pytest -q` → **202 passed** in `183.07s` (`0` failures, `0` warnings reported).
- **Ruff lint & format:**
  - `ruff check wsnsim tests` → **All checks passed!**
  - `ruff format --check wsnsim/sending.py tests/test_sending.py` → **2 files already formatted**.

## C. Final Sending-Rule Comparison (Section 7.2 Protocol)

### Parameters Used
- **3-flag `plain` & `hesitant` (freshly retuned on production 3-flag code):** Optuna `TPESampler(multivariate=True, seed=7)`, `12` tuning seeds (`101..112`), scenario `some_noisy`, `80` trials per rule with exchange at trial `65` (8 workers; total tuning time `1457.2s`). Stricter tuning limits: `caught_share >= 0.96`, `max_error <= [1.9, 4.75, 4.75]`.
  - **Plain (3-flag) winner** (tuning score `9606.75`, before exchange `9326.33`): `mild_limits = [4.222, 10.791, 10.451]`, `timer_rounds = 88`, `window = 2`.
  - **Hesitant (3-flag) winner** (tuning score `10836.33`, before exchange `10617.0`): `mild_limits = [3.885, 17.051, 10.763]`, `timer_rounds = 59`, `noise_factor = 0.7169`, `max_window = 10`.
- **1-flag historical rows (`Paper limits, sent once, one flag`, `Plain, tuned, one flag`, `Hesitant, tuned, one flag`):** executed via an isolated 1-flag compatibility harness (outside `wsnsim/`) on the same 40 seeds (`3001..3040`). The tuned 1-flag settings come from `docs/reports/hesitation_check.md` (300 Optuna trials, seeds `101..112`, `some_noisy`):
  - **Plain (1-flag):** `mild_limits = [1.504, 17.13, 3.449]`, `timer_rounds = 70`, `window = 1`.
  - **Hesitant (1-flag):** `mild_limits = [1.504, 17.13, 3.449]`, `timer_rounds = 70`, `noise_factor = 0.4946`, `max_window = 1`.

*(Note on tuning budget: the new 3-flag rules used `80` trials per rule vs. `300` trials in the historical 1-flag `hesitation_check.md` and `final_report.md`. Even with fewer trials, the 3-flag rules dramatically outperform the 1-flag rules.)*

### 8-Variant × 4-Scenario Table (`regions` router, 40 seeds `3001..3040`)

Each cell shows `covered_rounds` (mean ± std), then `caught_share`. A `*` marks a row that breaks at least one limit (`caught_share >= 0.95`, `error_temperature <= 2.0`, `error_moisture <= 5.0`, `error_humidity <= 5.0`).

| Protocol | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Paper, own_trigger | 1920 ± 375, 0.9515 * | 1856 ± 337, 0.9492 * | 1695 ± 235, 0.9481 * | 1685 ± 249, 0.9470 * |
| Paper, always | 1885 ± 354, 0.9978 | 1829 ± 314, 0.9965 | 1679 ± 228, 0.9936 | 1673 ± 241, 0.9944 |
| Paper limits, sent once, one flag (hist.) | 4189 ± 193, 0.9384 * | 3638 ± 191, 0.9408 * | 2726 ± 153, 0.9502 | 2959 ± 223, 0.9466 * |
| Paper limits, sent once, three flags | 4013 ± 215, 0.9924 | 3450 ± 212, 0.9912 | 2621 ± 172, 0.9897 | 2870 ± 213, 0.9903 |
| Plain, tuned, one flag (hist.) | 3748 ± 159, 0.9501 | 2711 ± 190, 0.9577 | 1951 ± 131, 0.9633 | 2615 ± 185, 0.9567 |
| Hesitant, tuned, one flag (hist.) | 3748 ± 159, 0.9501 | 2712 ± 190, 0.9577 | 2090 ± 125, 0.9620 | 2680 ± 188, 0.9523 |
| **Plain, tuned, three flags** | **11843 ± 1186, 0.9759** | **9416 ± 924, 0.9720** | **6696 ± 639, 0.9670** | **7336 ± 624, 0.9702** |
| Hesitant, tuned, three flags | 11726 ± 1171, 0.9759 | 10630 ± 1036, 0.9588 | 9154 ± 866, 0.9385 * | 9473 ± 884, 0.9400 * |

### Failed Limits Detail
- `Paper, own_trigger`: `good` fails `error_temperature` (3.06), `error_moisture` (6.76), `error_humidity` (7.00); `some_noisy`, `many_noisy`, `few_very_noisy` fail `caught_share` and all three errors.
- `Paper limits, sent once, one flag`: fails `caught_share` in `good` (0.9384), `some_noisy` (0.9408), `few_very_noisy` (0.9466).
- `Hesitant, tuned, three flags`: fails `caught_share` in `many_noisy` (0.9385) and `few_very_noisy` (0.9400).
- `Paper, always`, `Paper limits, sent once, three flags`, `Plain, tuned, one flag`, `Hesitant, tuned, one flag`, and **`Plain, tuned, three flags`** pass every limit in all four scenarios.

## D. Improvement Analysis

Formula: `((new_value - old_value) / old_value) * 100` on mean `covered_rounds`.

| Comparison | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| **Plain 3-flag vs Plain 1-flag** | **+216.0%** | **+247.3%** | **+243.1%** | **+180.6%** |
| **Hesitant 3-flag vs Hesitant 1-flag** | **+212.9%** | **+291.9%** | **+338.0%** (fails*) | **+253.5%** (fails*) |
| **Hesitant 3-flag vs Plain 3-flag** | -1.0% | +12.9% | +36.7% (fails*) | +29.1% (fails*) |
| Paper-limits once: 3-flag vs 1-flag | -4.2% | -5.2% | -3.8% | -3.0% |
| Plain 3-flag vs Paper (`own_trigger`) | **+516.7%** | **+407.4%** | **+295.0%** | **+335.3%** |

Key takeaways:
1. Fixing the shared flag at fixed paper limits costs `3.0%–5.2%` of coverage, because it stops masking events and raises `caught_share` by **`+4.0` to `+5.4` percentage points** (`0.938–0.950` → `0.990–0.992`).
2. Once retuned with three flags, those recovered events let the optimizer widen mild limits (`~4 °C` temperature, `~10–17%` moisture/humidity vs. `1.50 °C` / `3.45%` under one flag), cutting `send_rate` to `0.071–0.118` and boosting valid coverage by **`+180.6%` to `+247.3%`** for `plain`.
3. **Consistency across all four scenarios:** `Plain, tuned, three flags` improves coverage massively and holds **every** limit across all four scenarios. `Hesitant, tuned, three flags` covers `12.9%` more in `some_noisy` (valid), `-1.0%` in `good` (valid), and higher raw rounds in `many_noisy`/`few_very_noisy` — **but fails `caught_share < 0.95`** in both heavily noisy scenarios, so it is **not** strictly better overall with this tuning target.

## E. Routing Comparison (Separate from Sending-Rule Performance)

Main field, 40 seeds (`3001..3040`), `always` forwarding, using the corrected 3-flag tuned `plain` and `hesitant` settings above (no routing algorithm was changed).

### Scenario `some_noisy`

| Router | Sending rule | `covered_rounds` (mean ± std) | `first_dead` | `caught_share` | `send_rate` | Capped | Limits |
|---|---|---|---|---|---|---|---|
| direct | every_round | 703 ± 30 | 300 | 0.9917 | 1.0000 | 0 | yes |
| regions | every_round | 1021 ± 41 | 592 | 0.9916 | 1.0000 | 0 | yes |
| leach | every_round | 1293 ± 12 | 515 | 0.9919 | 1.0000 | 0 | yes |
| **deec** | every_round | **1400 ± 13** | 627 | 0.9913 | 1.0000 | 0 | yes |
| direct | plain (3f) | 8745 ± 931 | 2254 | 0.9745 | 0.0837 | 30 | yes |
| regions | plain (3f) | 9416 ± 924 | 4280 | 0.9720 | 0.0869 | 0 | yes |
| leach | plain (3f) | 9588 ± 734 | 4593 | 0.9746 | 0.0890 | 0 | yes |
| **deec** | plain (3f) | **10738 ± 722** | 5914 | 0.9738 | 0.0905 | 0 | yes |
| direct | hesitant (3f) | 8990 ± 877 | 3242 | 0.9624 | 0.0785 | 28 | yes |
| leach | hesitant (3f) | 10226 ± 766 | 5822 | 0.9613 | 0.0800 | 0 | yes |
| regions | hesitant (3f) | 10630 ± 1036 | 6070 | 0.9588 | 0.0789 | 0 | yes |
| **deec** | hesitant (3f) | **11695 ± 804** | 7602 | 0.9600 | 0.0804 | 0 | yes |

### Scenario `good`

| Router | Sending rule | `covered_rounds` (mean ± std) | `first_dead` | `caught_share` | `send_rate` | Capped | Limits |
|---|---|---|---|---|---|---|---|
| direct | every_round | 703 ± 30 | 300 | 0.9931 | 1.0000 | 0 | yes |
| regions | every_round | 1021 ± 41 | 592 | 0.9929 | 1.0000 | 0 | yes |
| leach | every_round | 1293 ± 12 | 515 | 0.9933 | 1.0000 | 0 | yes |
| **deec** | every_round | **1400 ± 13** | 627 | 0.9927 | 1.0000 | 0 | yes |
| direct | plain (3f) | 9839 ± 907 | 4022 | 0.9772 | 0.0711 | 32 | yes |
| leach | plain (3f) | 11262 ± 895 | 6834 | 0.9781 | 0.0716 | 0 | yes |
| regions | plain (3f) | 11843 ± 1186 | 7245 | 0.9759 | 0.0707 | 0 | yes |
| **deec** | plain (3f) | **12936 ± 991** | 8978 | 0.9777 | 0.0716 | 0 | yes |
| direct | hesitant (3f) | 9686 ± 886 | 3968 | 0.9772 | 0.0720 | 30 | yes |
| leach | hesitant (3f) | 11083 ± 882 | 6775 | 0.9782 | 0.0726 | 0 | yes |
| regions | hesitant (3f) | 11726 ± 1171 | 7175 | 0.9759 | 0.0717 | 0 | yes |
| **deec** | hesitant (3f) | **12759 ± 950** | 8957 | 0.9777 | 0.0726 | 0 | yes |

Routing deltas (vs. `regions` under the same sending rule):
- **`some_noisy`:** `DEEC` leads `regions` by **`+37.1%`** (`every_round`), **`+14.0%`** (`plain`), and **`+10.0%`** (`hesitant`). `LEACH` is `+26.7%` (`every_round`), `+1.8%` (`plain`), and `-3.8%` (`hesitant`).
- **`good`:** `DEEC` leads `regions` by **`+37.1%`** (`every_round`), **`+9.2%`** (`plain`), and **`+8.8%`** (`hesitant`). `LEACH` is `+26.7%` (`every_round`), `-4.9%` (`plain`), and `-5.5%` (`hesitant`).

Every routing row in both scenarios passed all four limits.

## F. Conclusion

1. **Does the three-flag fix resolve the identified bug?** **Yes.** Overlapping crossings across temperature, moisture, and humidity are no longer masked, verified by both unit regression tests and the full 40-seed simulation (`caught_share` at fixed paper limits rose from `0.938–0.950` to `0.990–0.992`).
2. **Do the new results reproduce the scratch report (`docs/reports/final_report.md`)?** **Yes.** The four paper/sent-once rows match `final_report.md` §7.2 to the exact rounded integer; retuned 3-flag `plain` passes all 4 scenarios (`6696–11843` rounds vs. `7278–12283` at 300 trials); retuned 3-flag `hesitant` matches the exact failure pattern in `many_noisy`/`few_very_noisy`; and `DEEC` consistently leads `regions` by `~9%–14%` under 3-flag rules.
3. **Strongest valid sending rule across all four scenarios:** **`Plain, tuned, three flags`** (`mild_limits = [4.222, 10.791, 10.451]`, `timer_rounds = 88`, `window = 2`), because it holds every event-detection and error limit in all four noise scenarios while delivering **`+295%` to `+517%`** more coverage than Maurya & Jain (2016).
4. **Does hesitant sending beat plain sending under three flags?** Not unambiguously with single-scenario tuning: it gains `+12.9%` in `some_noisy` (passing all limits) and `-1.0%` in `good`, but fails `caught_share >= 0.95` in `many_noisy` (`0.9385`) and `few_very_noisy` (`0.9400`).
5. **Remaining limitations:**
   - `config.yaml` still holds the old `# first guess` sending parameters (not overwritten automatically).
   - Retuning used `80` Optuna trials per rule instead of `300`, and no full DEAP GA run (`docs/reports/ga.md`) has been executed yet.
   - Weather is simulated, links are lossless, sleeping costs zero energy, and DEEC uses exact living-average energy (`average_alive_energy`).
   - `docs/reports/hesitation_check.md` and `docs/reports/final_tables.md` were preserved untouched and reflect pre-fix / untuned runs.
