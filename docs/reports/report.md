# Hesitant fuzzy sending in a farm sensor network: results and build issues

Personal reference, 2026-12-29. Covers modules M1.1 to M3.3. The GA tuner is built, but its full run has not been done, so there are no GA results yet. The final runs work, but their numbers are provisional until the GA winners are in config.yaml.

## Abstract

We rebuilt the sensor network protocol of Maurya and Jain (2016) in a simulator and matched its four published numbers within 5.3%. We then compared three sending rules on a 200 m field with 400 nodes: the paper's rule, a tuned plain rule, and a tuned hesitant rule that averages more readings when a sensor is noisy.

Both tuned rules keep the field covered longer than the paper's protocol, by 13% to 88% depending on the scenario. Hesitation itself adds nothing with good sensors or in the scenario used for tuning. It adds 7.7% when half the sensors have 4 times the noise, and 3.2% when 30% have 6 times the noise.

LEACH and DEEC keep the field covered longer than our routing once they use the same hesitant rule: DEEC by 32% in `some_noisy` and 19% in `good`. Our full protocol still beats LEACH and DEEC when those send every round. The gain comes from the sending rule, not from our routing. Section 4 has the numbers.

A first version of this comparison showed gains of 6.4% and 25.3%. Much of that came from an unfair search. Section 5 explains it.

## 1. Setup

### Network

| Item | Match field | Main field |
|---|---|---|
| Side | 100 m | 200 m |
| Nodes | 100 | 400 |
| Total battery | 56.4 J | 225.6 J |
| Used for | matching the paper | comparing the rules |

The field has nine regions and one base station in the centre. Batteries hold 0.3, 0.6 or 0.9 J. One round is 15 minutes.

### Sending rules

A node sends when a rigid limit is crossed, when a reading changes by at least the mild limit, or when its timer runs out. The rigid limits are 35 °C, 30% soil moisture and 30% humidity.

| Rule | Readings averaged | While a limit stays crossed | Forwarding by cluster heads |
|---|---|---|---|
| paper | 1 | sends every round | only when the head's own reading triggers |
| plain | fixed window, tuned | sends once | always |
| hesitant | 1 + floor(π · M + 0.5) | sends once | always |

Hesitation is π = κ · s · √2 / (κ · s · √2 + T2). Here s is the node's own noise estimate, T2 the mild limit, κ the `noise_factor` and M the `max_window`.

### Sensor scenarios

| Scenario | Share of bad sensors | Their noise |
|---|---|---|
| good | 0% | normal |
| some_noisy | 30% | 3 times |
| many_noisy | 50% | 4 times |
| few_very_noisy | 30% | 6 times |

### Metrics

- `covered_rounds` is the headline number: the round when less than 90% of the field is still in range of a living node.
- `caught_share` is the share of limit crossings the base station knows about within 4 rounds. It must be at least 0.95.
- The three errors are the root mean square difference between the base station's record and the true value. The limits are 2 °C, 5% and 5%.
- `send_rate` is the share of living node-rounds in which a node decides to send.

### Tuning

Each rule got 300 Optuna trials on 12 tuning seeds in `some_noisy`. Tuning uses stricter limits: a caught share of 0.96 and errors of 1.9, 4.75 and 4.75. Results come from 20 other seeds. Values are mean ± standard deviation over those seeds.

## 2. Baseline match

Median over 20 seeds on the match field, with the paper's rule and routing.

| Metric | Paper | Ours, match seeds | Off | Ours, 40 check seeds | Off | Check range |
|---|---|---|---|---|---|---|
| first_dead | 1408 | 1408.5 | 0.0% | 1489.5 | 5.8% | 1038 to 2322 |
| half_dead | 3211 | 3096 | 3.6% | 3216 | 0.2% | 2018 to 3543 |
| all_dead | 7878 | 7969.5 | 1.2% | 8473 | 7.6% | 5722 to 13292 |
| packets_to_bs | 63090 | 66457.5 | 5.3% | 66880.5 | 6.0% | 65413 to 69033 |

Every deviation is within the 10% tolerance. Six weather values were tuned to get this match, so it shows that the simulator can reproduce the paper. It does not prove that the paper used the same weather.

## 3. Routing comparison

All four routers use the paper's sending rule and good sensors, over the 20 test seeds. The regions router forwards only on the head's own trigger. The others always forward. LEACH and DEEC are the friend's code.

### Match field, 100 m

| Metric | regions | direct | LEACH | DEEC |
|---|---|---|---|---|
| first_dead | 1704 ± 297 | 2311 ± 334 | 1054 ± 180 | 1506 ± 206 |
| half_dead | 3069 ± 300 | 4136 ± 280 | 2663 ± 277 | 2698 ± 259 |
| all_dead | 8334 ± 1009 | 11533 ± 1070 | 5509 ± 573 | 3260 ± 201 |
| packets_to_bs | 66920 ± 768 | 233004 ± 1406 | 20303 ± 1337 | 14751 ± 827 |
| covered_rounds | 3048 ± 372 | 4359 ± 527 | 2958 ± 327 | 2829 ± 263 |
| caught_share | 0.956 ± 0.015 | 0.998 ± 0.001 | 0.998 ± 0.002 | 0.998 ± 0.002 |
| error_temperature | 3.05 ± 0.32 | 0.67 ± 0.01 | 0.67 ± 0.01 | 0.67 ± 0.02 |
| error_moisture | 7.39 ± 1.10 | 1.45 ± 0.01 | 1.44 ± 0.01 | 1.44 ± 0.01 |
| error_humidity | 6.98 ± 0.81 | 1.89 ± 0.04 | 1.90 ± 0.04 | 1.89 ± 0.04 |
| send_rate | 0.490 ± 0.037 | 0.495 ± 0.034 | 0.490 ± 0.034 | 0.496 ± 0.036 |

### Main field, 200 m

| Metric | regions | direct | LEACH | DEEC |
|---|---|---|---|---|
| first_dead | 1071 ± 233 | 591 ± 128 | 1122 ± 225 | 1335 ± 257 |
| half_dead | 2735 ± 312 | 2904 ± 421 | 2326 ± 251 | 2516 ± 282 |
| all_dead | 7547 ± 847 | 11078 ± 1017 | 5414 ± 513 | 3315 ± 184 |
| packets_to_bs | 217608 ± 699 | 658884 ± 6131 | 48498 ± 2602 | 47153 ± 2928 |
| covered_rounds | 2008 ± 330 | 1570 ± 215 | 2291 ± 333 | 2459 ± 340 |
| caught_share | 0.949 ± 0.023 | 0.997 ± 0.001 | 0.998 ± 0.001 | 0.997 ± 0.001 |
| error_temperature | 3.08 ± 0.29 | 0.67 ± 0.01 | 0.67 ± 0.01 | 0.67 ± 0.01 |
| error_moisture | 6.99 ± 1.11 | 1.44 ± 0.01 | 1.44 ± 0.01 | 1.44 ± 0.01 |
| error_humidity | 7.04 ± 0.67 | 1.90 ± 0.04 | 1.90 ± 0.04 | 1.90 ± 0.04 |
| send_rate | 0.489 ± 0.040 | 0.491 ± 0.040 | 0.491 ± 0.035 | 0.492 ± 0.036 |

What this shows:

- On 100 m, sending straight to the base station covers the field longest. Cluster heads do not pay off at that size.
- On 200 m the order turns around. Direct sending is the worst, and DEEC covers the field 22% longer than the paper's routing.
- The paper's routing has the largest errors because its cluster heads drop packets. With always forwarding it covered 1969 rounds on 200 m, against 2008 (module M2.1).
- DEEC and LEACH beat our routing here under the paper's sending rule. They also beat it under the tuned hesitant rule, see the final runs in section 4.

## 4. Sending rule comparison

Main field, regions router, 20 test seeds.

### Headline: covered rounds

| Scenario | Paper | Plain | Hesitant | Plain vs paper | Hesitant vs paper | Hesitant vs plain | Seeds higher / lower / equal | Wilcoxon p |
|---|---|---|---|---|---|---|---|---|
| good | 2008 | 3773 | 3772 | +88% | +88% | 0.0% | 0 / 1 / 19 | 0.32 |
| some_noisy | 1934 | 2704 | 2698 | +40% | +40% | -0.2% | 9 / 11 / 0 | 0.41 |
| many_noisy | 1739 | 1960 | 2111 | +13% | +21% | +7.7% | 20 / 0 / 0 | 8.8e-05 |
| few_very_noisy | 1730 | 2567 | 2650 | +48% | +53% | +3.2% | 20 / 0 / 0 | 8.8e-05 |

The gain over the paper mixes three changes: always forwarding, sending once per crossing, and tuning. Only the last comparison isolates hesitation, because both winners share the same limits and timer.

### Winning settings

| Setting | Plain | Hesitant |
|---|---|---|
| mild limit, temperature | 1.504 °C | 1.504 °C |
| mild limit, moisture | 17.13% | 17.13% |
| mild limit, humidity | 3.449% | 3.449% |
| timer | 70 rounds | 70 rounds |
| window | 1 | set by hesitation, 1 or 2 |
| noise_factor κ | not used | 0.4946 |
| max_window M | not used | 1 |
| score before the exchange | 2724.08 | 2814.67 |
| final tuning score | 2811.5 | 2814.67 |

### All metrics

half_dead, all_dead and packets_to_bs come from a rerun with the rounded settings above. In that rerun, mean covered_rounds matched the saved report within 2 rounds. No run reached the round limit.

**Scenario good**

| Metric | Paper | Plain | Hesitant |
|---|---|---|---|
| first_dead | 1071 ± 233 | 2181 ± 264 | 2181 ± 264 |
| half_dead | 2735 ± 312 | 5220 ± 83 | 5220 ± 83 |
| all_dead | 7547 ± 847 | 12216 ± 385 | 12216 ± 385 |
| packets_to_bs | 217608 ± 699 | 241964 ± 800 | 241964 ± 800 |
| covered_rounds | 2008 ± 330 | 3773 ± 162 | 3772 ± 163 |
| caught_share | 0.9493 ± 0.0229 | 0.9486 ± 0.0096 | 0.9486 ± 0.0096 |
| error_temperature | 3.08 ± 0.29 | 0.63 ± 0.00 | 0.63 ± 0.00 |
| error_moisture | 6.99 ± 1.11 | 1.61 ± 0.03 | 1.61 ± 0.03 |
| error_humidity | 7.04 ± 0.67 | 1.61 ± 0.00 | 1.61 ± 0.00 |
| send_rate | 0.4892 ± 0.0399 | 0.2592 ± 0.0026 | 0.2592 ± 0.0026 |
| holds all limits | no | no, caught_share | no, caught_share |

**Scenario some_noisy**

| Metric | Paper | Plain | Hesitant |
|---|---|---|---|
| first_dead | 1033 ± 204 | 781 ± 114 | 782 ± 114 |
| half_dead | 2608 ± 286 | 3407 ± 60 | 3412 ± 59 |
| all_dead | 7301 ± 810 | 10957 ± 451 | 10959 ± 452 |
| packets_to_bs | 217613 ± 690 | 234125 ± 1431 | 234130 ± 1433 |
| covered_rounds | 1934 ± 314 | 2704 ± 162 | 2698 ± 166 |
| caught_share | 0.9483 ± 0.0210 | 0.9560 ± 0.0086 | 0.9560 ± 0.0086 |
| error_temperature | 2.88 ± 0.24 | 0.81 ± 0.01 | 0.81 ± 0.01 |
| error_moisture | 5.67 ± 0.77 | 2.26 ± 0.03 | 2.26 ± 0.03 |
| error_humidity | 6.74 ± 0.59 | 2.26 ± 0.02 | 2.26 ± 0.02 |
| send_rate | 0.5093 ± 0.0395 | 0.3543 ± 0.0042 | 0.3542 ± 0.0042 |
| holds all limits | no | yes | yes |

**Scenario many_noisy**

| Metric | Paper | Plain | Hesitant |
|---|---|---|---|
| first_dead | 860 ± 152 | 659 ± 88 | 731 ± 95 |
| half_dead | 2245 ± 162 | 2298 ± 48 | 2455 ± 49 |
| all_dead | 6877 ± 649 | 9689 ± 314 | 9848 ± 305 |
| packets_to_bs | 217778 ± 747 | 227612 ± 1383 | 228553 ± 1358 |
| covered_rounds | 1739 ± 208 | 1960 ± 119 | 2111 ± 109 |
| caught_share | 0.9490 ± 0.0201 | 0.9618 ± 0.0082 | 0.9608 ± 0.0084 |
| error_temperature | 2.55 ± 0.20 | 1.15 ± 0.01 | 1.17 ± 0.01 |
| error_moisture | 5.25 ± 0.45 | 3.36 ± 0.03 | 3.43 ± 0.03 |
| error_humidity | 6.35 ± 0.44 | 3.36 ± 0.03 | 2.67 ± 0.02 |
| send_rate | 0.5712 ± 0.0383 | 0.4615 ± 0.0061 | 0.4397 ± 0.0057 |
| holds all limits | no | yes | yes |

**Scenario few_very_noisy**

| Metric | Paper | Plain | Hesitant |
|---|---|---|---|
| first_dead | 738 ± 97 | 633 ± 80 | 732 ± 108 |
| half_dead | 2266 ± 180 | 3221 ± 62 | 3352 ± 58 |
| all_dead | 7157 ± 746 | 10758 ± 501 | 10907 ± 465 |
| packets_to_bs | 217917 ± 610 | 233256 ± 1633 | 233861 ± 1486 |
| covered_rounds | 1730 ± 200 | 2567 ± 175 | 2650 ± 168 |
| caught_share | 0.9486 ± 0.0187 | 0.9552 ± 0.0089 | 0.9509 ± 0.0089 |
| error_temperature | 2.83 ± 0.22 | 1.23 ± 0.02 | 0.99 ± 0.01 |
| error_moisture | 6.22 ± 0.65 | 3.57 ± 0.06 | 3.71 ± 0.05 |
| error_humidity | 7.02 ± 0.52 | 3.57 ± 0.06 | 2.83 ± 0.03 |
| send_rate | 0.5719 ± 0.0412 | 0.3707 ± 0.0051 | 0.3589 ± 0.0044 |
| holds all limits | no | yes | yes |

The paper's protocol breaks the caught share and all three error limits in every scenario.

Two results go against us:

- In all three noisy scenarios the first node dies earlier under both tuned rules than under the paper's rule. In `some_noisy` it is round 781 against 1033. Noisy nodes send too often and drain first.
- In `good`, both tuned rules miss the 95% limit by 0.14 points, because tuning only looked at `some_noisy`.

### Why hesitation does so little here

With M = 1 the window is 2 once π reaches 0.5, and 1 below that. That happens when the noise s is at least T2 / (κ · √2). So the winning hesitant rule is a switch, not a gradual scale.

| Quantity | Switches to 2 readings at noise | Bad sensor, some_noisy | Bad sensor, many_noisy | Bad sensor, few_very_noisy |
|---|---|---|---|---|
| temperature | 2.15 °C | 1.34 | 1.79 | 2.69, switches |
| moisture | 24.5% | 4.03 | 5.37 | 8.06 |
| humidity | 4.93% | 4.03 | 5.37, switches | 8.06, switches |

In `some_noisy` no sensor is noisy enough to switch, apart from chance swings in the noise estimate. The hesitant rule then acts like the plain rule. The error rows agree: humidity error drops in the two noisier scenarios, and temperature error drops only in `few_very_noisy`.

### Sweep of the hesitation strength

This is a diagnostic with the same limits and timer for every row. The κ values were not chosen by tuning, so do not quote the best row as a result. Each cell shows covered_rounds and, after the comma, caught_share.

| κ | Tuning score | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|---|
| plain | -0.0001 | 3774, 0.9486 | 2705, 0.9560 | 1961, 0.9618 | 2567, 0.9552 |
| 0.3 | 2810.5 | 3774, 0.9486 | 2705, 0.9560 | 1961, 0.9618 | 2574, 0.9549 |
| 0.4946 | 2814.0 | 3774, 0.9486 | 2698, 0.9560 | 2111, 0.9608 | 2652, 0.9509 |
| 0.6 | -0.0036 | 3773, 0.9486 | 2739, 0.9557 | 2275, 0.9566 | 2653, 0.9509 |
| 0.7125 | -0.0130 | 3773, 0.9486 | 2853, 0.9552 | 2394, 0.9529 | 2654, 0.9509 |
| 0.9 | -0.1048 | 3773, 0.9486 | 3134, 0.9508 | 2404, 0.9528 | 2655, 0.9509 |

What this shows:

- Stronger hesitation buys more covered rounds and costs caught events. In `some_noisy`, κ = 0.9 gives 16% more rounds than plain and 0.5 points fewer caught events.
- Tuning rejected κ = 0.6 because its caught share was 0.0002 under the 0.96 tuning limit. The winners sit right on that limit. Rounding the plain settings to four digits also breaks it, as the first row shows.
- On the test seeds, κ = 0.9 still held every real limit in the three noisy scenarios. The 0.0% to 7.7% result may therefore understate hesitation.
- The plain rule could also trade caught events for lifetime, for example with looser mild limits. The fair test compares both rules at the same caught share. That test does not exist yet.

### GA tuner (M3.1)

There are no tuned results yet. `python -m wsnsim.cli tune` tunes both rules with the same score, tuning seeds and scenario as section 4.

| Item | Value |
|---|---|
| Population and generations | 40 and 40 |
| Settings scored per rule | 1560, against 300 trials in section 4 |
| Simulator runs in total | 37440 |
| Settings kept unchanged each generation | 2 |
| GA seed | 11 |

Tests with small or made-up scores show that the best score never drops, that a setting with a broken limit never beats one that holds them all, and that the same seed gives the same winner.

A shortened run on the full field was stopped after 10 minutes. It had finished only the first generation of the plain rule: best score -1.35, mean -8.92. So none of the 40 starting settings held all tuning limits, including the two from config.yaml.

### Final runs (M3.2)

Main field, 20 test seeds, nine rows, scenarios `some_noisy` and `good`. These are provisional: the GA has not run. The limits are checked on the mean over the seeds.

**With the tuned settings of the hesitation check.** This run used the rounded winners from the table "Winning settings" above, through a temporary config file. They were tuned on the regions router only.

| Covered rounds | some_noisy | good |
|---|---|---|
| DEEC, hesitant | 3572 | 4494 |
| LEACH, hesitant | 3433 | 4029 |
| regions, plain | 2705 | 3774 |
| regions, hesitant (our protocol) | 2698 | 3774 |
| direct, hesitant | 2385 | 2723 |
| regions, paper rule, own_trigger (the paper) | 1934 | 2008 |
| regions, paper rule, always | 1928 | 1969 |
| DEEC, every round | 1401 | 1401 |
| LEACH, every round | 1293 | 1293 |

What this shows:

- With the same sending rule, DEEC covers the field 32% longer than our routing in `some_noisy` and 19% longer in `good`. LEACH covers it 27% and 7% longer. Our routing is not better than theirs.
- Our full protocol covers 1.9 times as many rounds as DEEC with every_round in `some_noisy` and 2.7 times in `good`. The sending rule makes that difference.
- Cluster heads are worth having at 200 m: our routing covers 13% and 39% more rounds than direct sending under the same rule.
- Always forwarding alone does not extend the paper's lifetime. It fixes the caught share and the errors.
- In `some_noisy` every tuned row holds all limits. In `good` every tuned row misses the caught share by 0.07 to 0.16 points.

Every metric, scenario `some_noisy`:

| router | sending rule | forwarding | runs | covered_rounds | first_dead | half_dead | all_dead | packets_to_bs | caught_share | error_temperature | error_moisture | error_humidity | send_rate | capped runs | holds limits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| leach | every_round | always | 20 | 1293 ± 14 | 517 ± 20 | 1265 ± 10 | 2189 ± 47 | 25929 ± 333 | 0.9918 ± 0.0025 | 0.83 ± 0.01 | 2.48 ± 0.03 | 2.48 ± 0.03 | 1.0000 ± 0.0000 | 0 | yes |
| deec | every_round | always | 20 | 1401 ± 14 | 625 ± 31 | 1407 ± 12 | 1597 ± 13 | 25930 ± 152 | 0.9921 ± 0.0023 | 0.83 ± 0.01 | 2.48 ± 0.02 | 2.48 ± 0.02 | 1.0000 ± 0.0000 | 0 | yes |
| leach | hesitant | always | 20 | 3433 ± 100 | 1003 ± 52 | 2967 ± 332 | 6884 ± 274 | 62372 ± 538 | 0.9556 ± 0.0068 | 0.82 ± 0.01 | 2.29 ± 0.04 | 2.29 ± 0.03 | 0.3593 ± 0.0039 | 0 | yes |
| deec | hesitant | always | 20 | 3572 ± 98 | 1238 ± 47 | 3048 ± 96 | 4261 ± 97 | 61633 ± 550 | 0.9568 ± 0.0068 | 0.84 ± 0.01 | 2.36 ± 0.03 | 2.36 ± 0.02 | 0.3709 ± 0.0032 | 0 | yes |
| regions | paper | own_trigger | 20 | 1934 ± 314 | 1033 ± 204 | 2608 ± 286 | 7301 ± 810 | 217613 ± 690 | 0.9483 ± 0.0210 | 2.88 ± 0.24 | 5.67 ± 0.77 | 6.74 ± 0.59 | 0.5093 ± 0.0395 | 0 | no: caught_share, error_temperature, error_moisture, error_humidity |
| regions | paper | always | 20 | 1928 ± 294 | 1048 ± 223 | 2574 ± 280 | 7022 ± 695 | 225867 ± 1905 | 0.9963 ± 0.0012 | 0.94 ± 0.01 | 2.53 ± 0.03 | 2.74 ± 0.02 | 0.5094 ± 0.0399 | 0 | yes |
| direct | hesitant | always | 20 | 2385 ± 194 | 427 ± 48 | 4961 ± 142 | 15936 ± 275 | 658884 ± 6131 | 0.9532 ± 0.0074 | 0.76 ± 0.01 | 2.08 ± 0.04 | 2.08 ± 0.03 | 0.3240 ± 0.0050 | 0 | yes |
| regions | plain | always | 20 | 2705 ± 163 | 781 ± 114 | 3407 ± 60 | 10956 ± 451 | 234125 ± 1431 | 0.9560 ± 0.0086 | 0.81 ± 0.01 | 2.26 ± 0.03 | 2.26 ± 0.02 | 0.3543 ± 0.0042 | 0 | yes |
| regions | hesitant | always | 20 | 2698 ± 165 | 782 ± 114 | 3412 ± 59 | 10959 ± 452 | 234130 ± 1433 | 0.9560 ± 0.0086 | 0.81 ± 0.01 | 2.26 ± 0.03 | 2.26 ± 0.02 | 0.3542 ± 0.0042 | 0 | yes |

Every metric, scenario `good`:

| router | sending rule | forwarding | runs | covered_rounds | first_dead | half_dead | all_dead | packets_to_bs | caught_share | error_temperature | error_moisture | error_humidity | send_rate | capped runs | holds limits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| leach | every_round | always | 20 | 1293 ± 14 | 517 ± 20 | 1265 ± 10 | 2189 ± 47 | 25929 ± 333 | 0.9931 ± 0.0025 | 0.45 ± 0.00 | 1.34 ± 0.00 | 1.34 ± 0.00 | 1.0000 ± 0.0000 | 0 | yes |
| deec | every_round | always | 20 | 1401 ± 14 | 625 ± 31 | 1407 ± 12 | 1597 ± 13 | 25930 ± 152 | 0.9933 ± 0.0024 | 0.45 ± 0.00 | 1.34 ± 0.00 | 1.34 ± 0.00 | 1.0000 ± 0.0000 | 0 | yes |
| leach | hesitant | always | 20 | 4029 ± 86 | 2021 ± 84 | 4141 ± 69 | 7785 ± 233 | 79839 ± 583 | 0.9489 ± 0.0086 | 0.63 ± 0.00 | 1.61 ± 0.03 | 1.61 ± 0.00 | 0.2592 ± 0.0022 | 0 | no: caught_share |
| deec | hesitant | always | 20 | 4494 ± 78 | 2540 ± 120 | 4627 ± 81 | 5393 ± 43 | 80923 ± 677 | 0.9493 ± 0.0088 | 0.63 ± 0.00 | 1.61 ± 0.03 | 1.61 ± 0.00 | 0.2593 ± 0.0023 | 0 | no: caught_share |
| regions | paper | own_trigger | 20 | 2008 ± 330 | 1071 ± 233 | 2735 ± 312 | 7547 ± 847 | 217608 ± 699 | 0.9493 ± 0.0229 | 3.08 ± 0.29 | 6.99 ± 1.11 | 7.04 ± 0.67 | 0.4892 ± 0.0399 | 0 | no: caught_share, error_temperature, error_moisture, error_humidity |
| regions | paper | always | 20 | 1969 ± 313 | 1108 ± 243 | 2691 ± 298 | 7313 ± 767 | 226011 ± 1925 | 0.9975 ± 0.0013 | 0.67 ± 0.01 | 1.44 ± 0.01 | 1.90 ± 0.04 | 0.4894 ± 0.0404 | 0 | yes |
| direct | hesitant | always | 20 | 2723 ± 159 | 1176 ± 112 | 5476 ± 96 | 15974 ± 268 | 658884 ± 6131 | 0.9484 ± 0.0085 | 0.63 ± 0.00 | 1.62 ± 0.03 | 1.61 ± 0.00 | 0.2593 ± 0.0022 | 0 | no: caught_share |
| regions | plain | always | 20 | 3774 ± 164 | 2180 ± 263 | 5220 ± 83 | 12216 ± 385 | 241964 ± 800 | 0.9486 ± 0.0096 | 0.63 ± 0.00 | 1.61 ± 0.03 | 1.61 ± 0.00 | 0.2592 ± 0.0026 | 0 | no: caught_share |
| regions | hesitant | always | 20 | 3774 ± 164 | 2180 ± 263 | 5220 ± 83 | 12216 ± 385 | 241964 ± 800 | 0.9486 ± 0.0096 | 0.63 ± 0.00 | 1.61 ± 0.03 | 1.61 ± 0.00 | 0.2592 ± 0.0026 | 0 | no: caught_share |

**With config.yaml as it is now.** `sending.plain` and `sending.hesitant` still hold first guesses, and this is what `python -m wsnsim.cli final` gives today. All rows with a plain or hesitant rule catch only 73% to 77% of events, so their long lifetimes do not count. All 20 direct runs reached the 60000-round limit in both scenarios.

Scenario `some_noisy`:

| router | sending rule | forwarding | runs | covered_rounds | first_dead | half_dead | all_dead | packets_to_bs | caught_share | error_temperature | error_moisture | error_humidity | send_rate | capped runs | holds limits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| leach | every_round | always | 20 | 1293 ± 14 | 517 ± 20 | 1265 ± 10 | 2189 ± 47 | 25929 ± 333 | 0.9918 ± 0.0025 | 0.83 ± 0.01 | 2.48 ± 0.03 | 2.48 ± 0.03 | 1.0000 ± 0.0000 | 0 | yes |
| deec | every_round | always | 20 | 1401 ± 14 | 625 ± 31 | 1407 ± 12 | 1597 ± 13 | 25930 ± 152 | 0.9921 ± 0.0023 | 0.83 ± 0.01 | 2.48 ± 0.02 | 2.48 ± 0.02 | 1.0000 ± 0.0000 | 0 | yes |
| leach | hesitant | always | 20 | 11887 ± 494 | 6555 ± 441 | 12164 ± 512 | 28803 ± 1374 | 154858 ± 1624 | 0.7649 ± 0.0446 | 2.03 ± 0.01 | 2.28 ± 0.08 | 5.00 ± 0.03 | 0.0676 ± 0.0016 | 0 | no: caught_share, error_temperature, error_humidity |
| deec | hesitant | always | 20 | 13829 ± 564 | 8586 ± 606 | 14087 ± 567 | 17194 ± 384 | 153796 ± 1789 | 0.7662 ± 0.0438 | 2.03 ± 0.01 | 2.28 ± 0.08 | 5.00 ± 0.03 | 0.0682 ± 0.0018 | 0 | no: caught_share, error_temperature |
| regions | paper | own_trigger | 20 | 1934 ± 314 | 1033 ± 204 | 2608 ± 286 | 7301 ± 810 | 217613 ± 690 | 0.9483 ± 0.0210 | 2.88 ± 0.24 | 5.67 ± 0.77 | 6.74 ± 0.59 | 0.5093 ± 0.0395 | 0 | no: caught_share, error_temperature, error_moisture, error_humidity |
| regions | paper | always | 20 | 1928 ± 294 | 1048 ± 223 | 2574 ± 280 | 7022 ± 695 | 225867 ± 1905 | 0.9963 ± 0.0012 | 0.94 ± 0.01 | 2.53 ± 0.03 | 2.74 ± 0.02 | 0.5094 ± 0.0399 | 0 | yes |
| direct | hesitant | always | 20 | 10641 ± 741 | 3633 ± 466 | 22624 ± 1165 | 60000 ± 0 | 655513 ± 5731 | 0.7620 ± 0.0462 | 2.04 ± 0.01 | 2.23 ± 0.08 | 5.01 ± 0.03 | 0.0665 ± 0.0018 | 20 | no: caught_share, error_temperature, error_humidity |
| regions | plain | always | 20 | 13506 ± 678 | 7785 ± 1264 | 16927 ± 491 | 47630 ± 2581 | 279509 ± 1008 | 0.7332 ± 0.0403 | 2.00 ± 0.01 | 2.29 ± 0.11 | 4.90 ± 0.04 | 0.0631 ± 0.0016 | 0 | no: caught_share, error_temperature |
| regions | hesitant | always | 20 | 12721 ± 731 | 7176 ± 1190 | 16108 ± 559 | 45128 ± 2294 | 278185 ± 1134 | 0.7675 ± 0.0477 | 2.03 ± 0.01 | 2.25 ± 0.09 | 5.00 ± 0.04 | 0.0674 ± 0.0021 | 0 | no: caught_share, error_temperature, error_humidity |

Scenario `good`:

| router | sending rule | forwarding | runs | covered_rounds | first_dead | half_dead | all_dead | packets_to_bs | caught_share | error_temperature | error_moisture | error_humidity | send_rate | capped runs | holds limits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| leach | every_round | always | 20 | 1293 ± 14 | 517 ± 20 | 1265 ± 10 | 2189 ± 47 | 25929 ± 333 | 0.9931 ± 0.0025 | 0.45 ± 0.00 | 1.34 ± 0.00 | 1.34 ± 0.00 | 1.0000 ± 0.0000 | 0 | yes |
| deec | every_round | always | 20 | 1401 ± 14 | 625 ± 31 | 1407 ± 12 | 1597 ± 13 | 25930 ± 152 | 0.9933 ± 0.0024 | 0.45 ± 0.00 | 1.34 ± 0.00 | 1.34 ± 0.00 | 1.0000 ± 0.0000 | 0 | yes |
| leach | hesitant | always | 20 | 13203 ± 455 | 7856 ± 485 | 13932 ± 528 | 30321 ± 1207 | 156483 ± 1354 | 0.7691 ± 0.0474 | 2.06 ± 0.01 | 2.03 ± 0.09 | 5.02 ± 0.03 | 0.0604 ± 0.0014 | 0 | no: caught_share, error_temperature, error_humidity |
| deec | hesitant | always | 20 | 15394 ± 545 | 10341 ± 621 | 15965 ± 568 | 19167 ± 351 | 155372 ± 1360 | 0.7703 ± 0.0474 | 2.06 ± 0.01 | 2.03 ± 0.09 | 5.02 ± 0.03 | 0.0606 ± 0.0016 | 0 | no: caught_share, error_temperature, error_humidity |
| regions | paper | own_trigger | 20 | 2008 ± 330 | 1071 ± 233 | 2735 ± 312 | 7547 ± 847 | 217608 ± 699 | 0.9493 ± 0.0229 | 3.08 ± 0.29 | 6.99 ± 1.11 | 7.04 ± 0.67 | 0.4892 ± 0.0399 | 0 | no: caught_share, error_temperature, error_moisture, error_humidity |
| regions | paper | always | 20 | 1969 ± 313 | 1108 ± 243 | 2691 ± 298 | 7313 ± 767 | 226011 ± 1925 | 0.9975 ± 0.0013 | 0.67 ± 0.01 | 1.44 ± 0.01 | 1.90 ± 0.04 | 0.4894 ± 0.0404 | 0 | yes |
| direct | hesitant | always | 20 | 11596 ± 680 | 4871 ± 484 | 23504 ± 1113 | 60000 ± 0 | 654052 ± 5721 | 0.7657 ± 0.0482 | 2.06 ± 0.01 | 2.02 ± 0.09 | 5.02 ± 0.03 | 0.0604 ± 0.0015 | 20 | no: caught_share, error_temperature, error_humidity |
| regions | plain | always | 20 | 15490 ± 731 | 9832 ± 959 | 20276 ± 452 | 51836 ± 1664 | 280472 ± 801 | 0.7354 ± 0.0416 | 2.04 ± 0.00 | 2.12 ± 0.12 | 4.95 ± 0.04 | 0.0562 ± 0.0013 | 0 | no: caught_share, error_temperature |
| regions | hesitant | always | 20 | 14305 ± 818 | 9116 ± 887 | 19061 ± 417 | 48464 ± 1107 | 280142 ± 871 | 0.7714 ± 0.0502 | 2.06 ± 0.01 | 2.01 ± 0.10 | 5.02 ± 0.04 | 0.0604 ± 0.0017 | 0 | no: caught_share, error_temperature, error_humidity |

### Export for tables and heat maps (M3.3)

`python -m wsnsim.cli final` now also saves its tables to docs/reports/final_tables.md and one node file per run to results/final. This module adds no new metric.

| Item | Value |
|---|---|
| Runs, and node files | 360 and 360 |
| Size of all node files | 13.5 MB |
| Time from an empty results folder | 257 s |
| Files that disagree with their row in runs.csv (first_dead, all_dead, covered_rounds) | 0 |
| Table rows equal to the M3.2 rows above | 18 of 18 |

The saved tables use config.yaml as it is now, so they show the first guesses and not the tuned settings. Do not quote their plain and hesitant rows.

Each node file holds x, y, node_type, sensing_range, death_round and cell_end (50 × 50). It does not hold the side of the field, which is 200 m. As a check, one file was drawn as a rough text map. The real heat maps are the friend's part.

## 5. Issues during the build

### The first comparison was unfair

The first run of M2.5 used 4 tuning seeds and two independent searches.

| Scenario | First run, hesitant vs plain | After the fix |
|---|---|---|
| good | -0.2% | 0.0% |
| some_noisy | +6.4% | -0.2% |
| many_noisy | +25.3% | +7.7% |
| few_very_noisy | +2.0% | +3.2% |

What was wrong:

1. The two searches ended at very different limits. Plain got 3.1% for moisture and 13.7% for humidity. Hesitant got 16.0% and 3.7%. The plain search had missed a better setting: with the hesitant limits, plain scored 3015 against 2973 for its own winner.
2. Four seeds were too few. The caught share varies by about 0.02 between seeds for the plain rule, so a pass in tuning often became a fail on the test seeds. In the first run, 6 of the 8 tuned cells missed the 95% limit. After the fix, 2 of 8 miss it.
3. The headline table hid this. The 25.3% gain belonged to a setting at 94.95% caught events, just under the limit.

What changed: 12 tuning seeds, the same starting points for both rules, and an exchange after 250 of the 300 trials in which each rule tries the other's best limits. Plain's best score rose from 2724 to 2811.5 at the exchange.

One caution on my own check. After the first run I swapped the limits and still saw gains of 5% and 24%, and I said the result stood. That check used κ = 0.7125 from the weakly tuned run. With 12 seeds the tuner no longer accepts that κ at the new limits, because it misses the tuning limit on caught events.

### Bugs caught by review or tests

| Module | Problem | State |
|---|---|---|
| M1.5 | The engine did not take separate random generators for timers, noise and routing, and did not save who sent | fixed in round 2 |
| M1.6 | The true value left out each node's fixed offset, so the errors were wrong | fixed in round 2 |
| M1.7 | `baseline --tune` returned the wrong exit code | fixed in round 2 |
| M2.2 | The engine always used the paper's rule, so no run could use the plain rule | fixed in M2.3 |
| M2.5 | The small test gave plain 3 trials and hesitant 4, because queued trials were subtracted twice | fixed before the real run |
| M2.5 | A caught share of 0.9495 was printed as 0.950 next to "limit broken" | fixed, four decimals |

M3.2 passed its first review. While its tests were written, one worker failed with `ModuleNotFoundError` for a plug-in module name. The likely cause is that wsnsim/plugin_template.py was loaded both by path and as a normal import, and both share one Numba cache. The cause was not confirmed. The test now copies the file instead. The real `final` run did not hit it.

M3.3 passed its first review. It fixed two gaps found in the M3.2 review: node file names now include the forwarding, so the two paper rows no longer overwrite each other, and the runs no longer throw away the node data. Its first test version took 74 s, and removing a repeated run brought it to 51 s.

M3.1 passed its first review. Two problems were avoided in the plan. DEAP's own operators use Python's global random state, so the tuner has its own versions. Skipping unchanged children would have given the two rules different numbers of tuning runs, so every child is scored.

### The GA run is slower than expected

The first guess was one hour, based on the 11 minutes of `compare`. That was wrong. Early GA settings break the limits but keep nodes alive for a long time: three timed runs lasted 22058 to 50856 rounds, against about 11000 for the winners in section 4. Such runs took about 6 s of CPU time each. A full `tune` probably takes 2 to 8 hours, depending on how fast the search moves to settings that hold the limits. More than 8 processes gave no gain in a test with 24 runs.

### Mistakes in the 2016 paper

- Eq. (1) leaves out the cost of receiving packets. The published lifetimes are impossible without it, so our cluster heads pay for it.
- The printed distance formula rises with distance. Fig. 5 shows it falling, and we follow the figure.

### Problems still open

| Problem | Why it matters | When to fix |
|---|---|---|
| The friend's weather generator gives exactly the same arrays as our stand-in. Checked on seeds 1, 1001 and 2001 | It is not independent evidence. All results still rest on one set of weather formulas | before writing the paper |
| The DEEC router scales one head share by a node's energy over the average energy. It does not use the separate starting energies of our three node types | A reviewer may call it a simplified DEEC. Check it against the DEEC paper | before writing the paper |
| Tuning stops at the edge of the caught share limit. The GA uses the same score | Small changes flip a setting between valid and invalid | before the full `tune` run |
| A full `tune` run takes hours | Every change to the score or limits means running it again | before the full `tune` run |
| Changes were made after looking at the test seeds | The 20 test seeds are no longer fully unseen. New ones would be cleaner | before the final runs |
| 3 run pipelines exist, in experiments.py, menu.py and match_baseline.py | They can drift apart. M3.2 uses the one in experiments.py | any time |
| `final` does not delete old node files | If a router goes missing, its old heat map files stay next to newer results. Empty results/final first | any time |
| DEEC and LEACH beat our routing under the same sending rule | The paper cannot claim that our routing is better | before the full `tune` run |
| config.yaml still holds first guesses for both sending rules | `final` gives rows that break the limits | after the full `tune` run |
| A friend's file that fails while loading shows a raw Python error | Hard to read, no wrong results | any time |
| config.yaml accepts reversed ranges and duplicate keys | A typing slip can pass unnoticed | before pasting in the GA winners |
| Numba does not notice edits in imported files | Old code can run. Delete `wsnsim/__pycache__` after such edits | always |
| docs/design/sending.md says the tuned rules cover 6 to 7 times as many rounds as the paper | The real runs give 1.1 to 1.9 times | any time |

## 6. Limits of the study

- The weather is simulated, and six of its values were tuned to match the paper.
- No packet is lost on the radio. Only the radio uses battery.
- The base station knows every battery level exactly.
- The sensing ranges of 5, 15 and 20 m and all four noise scenarios are first guesses.
- The Wilcoxon p-values are not corrected for testing four scenarios. SciPy also changes its method when differences tie, so p-values should not be compared between rows.
- Each rule was tuned with one sampler seed.

## 7. What can be claimed today

Supported by the data:

- The simulator reproduces the paper's four numbers within 5.3%.
- On a 200 m field with the regions router, a tuned rule with always forwarding covers the field 13% to 88% longer than the paper's protocol, with smaller errors.
- With heavy sensor noise, averaging a second reading only on noisy sensors adds 3% to 8% more coverage at the same limits.

Not supported:

- That hesitation helps with good or mildly noisy sensors.
- That the hesitant window adapts gradually. The winner only switches between 1 and 2 readings.
- That our routing beats LEACH or DEEC. With the same hesitant rule both cover the field longer. Our protocol beats them only when they send every round.

## 8. Next steps

1. Compare plain and hesitant at equal caught share, for example by tuning both at limits of 0.95, 0.96 and 0.97. This answers the hesitation question better than one winner per rule.
2. Consider tuning on all four scenarios together, so the settings do not fail in `good`.
3. Run the GA (`tune`) after that decision, because it uses the same score. Then paste the winners from docs/reports/ga.md into config.yaml.
4. Decide with the professor what the paper claims, now that DEEC with the hesitant rule wins. One option is to present the sending rule as the contribution, because it helps every router tested.
5. Run `final` again with the GA winners, so that final_tables.md and the heat map files show the tuned settings.
6. Draw the heat maps from the node files in results/final.

## Reproduce

```
python -m wsnsim.cli baseline
python -m wsnsim.cli menu --field match
python -m wsnsim.cli menu --field main
python -m wsnsim.cli compare
python -m wsnsim.cli tune
python -m wsnsim.cli final
```

`compare` takes about 11 minutes and `tune` probably 2 to 8 hours. `final` takes about 4.5 minutes. The tuned final tables need the winning settings of section 4 in the `sending` section. In the menu, choose 5 to run all four routers. The menu does not print the errors, send_rate or standard deviations. Those, the κ sweep, and the half_dead, all_dead and packets_to_bs rows of section 4 came from a one-off script that is not in the repository.

Sources: docs/reports/baseline.md, docs/reports/hesitation_check.md and docs/reviews/.
