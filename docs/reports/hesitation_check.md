# Hesitation check

Main field, regions router. Weather source: friend. Both rules were tuned on 12 tuning seeds in scenario some_noisy with sampler seed 7, then run on 20 test seeds. Each rule had 300 trials, the enqueued points included. Both searches started from the mild limits and timer of the plain and of the hesitant rule in config.yaml, each with its own window settings from there. After 250 trials each search was also given the other rule's best mild limits and timer so far: plain with window 1 and with its own best window, hesitant with its own best noise_factor and max_window. A point already tried was not repeated. Plain and hesitant forward everything they receive. The paper's protocol uses the paper's rule and forwards only when the cluster head's own reading triggers.

Real limits, checked on the mean over the test seeds: caught_share at least 0.95, errors (temperature, moisture, humidity) at most 2, 5, 5. Table cells are mean ± standard deviation. A capped run reached the last round with nodes alive, so its lifetime numbers can be too low.

## Plain against hesitant, covered_rounds

Wilcoxon signed-rank test, two sided, paired by seed. Change is hesitant minus plain. Seeds lists how often hesitant was higher, lower and equal. The last column says whether each rule holds the real limits.

| Scenario | Plain mean | Hesitant mean | Change | Seeds | Wilcoxon | Holds real limits |
|---|---|---|---|---|---|---|
| good | 3773 | 3772 | -1 (-0.0%) | 0 / 1 / 19 | p = 0.3173 | plain no: caught_share; hesitant no: caught_share |
| some_noisy | 2704 | 2698 | -5 (-0.2%) | 9 / 11 / 0 | p = 0.4101 | plain yes; hesitant yes |
| many_noisy | 1960 | 2111 | +151 (+7.7%) | 20 / 0 / 0 | p = 8.845e-05 | plain yes; hesitant yes |
| few_very_noisy | 2567 | 2650 | +83 (+3.2%) | 20 / 0 / 0 | p = 8.832e-05 | plain yes; hesitant yes |

## Winning settings

| Setting | Plain | Hesitant |
|---|---|---|
| trials | 300 | 300 |
| best score before exchange | 2724.08 | 2814.67 |
| best tuning score | 2811.5 | 2814.67 |
| holds tuning limits | yes | yes |
| mild_temperature | 1.504 | 1.504 |
| mild_moisture | 17.13 | 17.13 |
| mild_humidity | 3.449 | 3.449 |
| timer_rounds | 70 | 70 |
| window | 1 | - |
| noise_factor | - | 0.4946 |
| max_window | - | 1 |

## Scenario good

| Metric | Paper's protocol | Plain | Hesitant |
|---|---|---|---|
| covered_rounds | 2008 ± 330 | 3773 ± 162 | 3772 ± 163 |
| first_dead | 1071 ± 233 | 2181 ± 264 | 2181 ± 264 |
| caught_share | 0.9493 ± 0.0229 | 0.9486 ± 0.0096 | 0.9486 ± 0.0096 |
| error_temperature | 3.08 ± 0.29 | 0.63 ± 0.00 | 0.63 ± 0.00 |
| error_moisture | 6.99 ± 1.11 | 1.61 ± 0.03 | 1.61 ± 0.03 |
| error_humidity | 7.04 ± 0.67 | 1.61 ± 0.00 | 1.61 ± 0.00 |
| send_rate | 0.4892 ± 0.0399 | 0.2592 ± 0.0026 | 0.2592 ± 0.0026 |
| holds real limits | no: caught_share, error_temperature, error_moisture, error_humidity | no: caught_share | no: caught_share |
| capped runs | 0 of 20 | 0 of 20 | 0 of 20 |

## Scenario some_noisy

| Metric | Paper's protocol | Plain | Hesitant |
|---|---|---|---|
| covered_rounds | 1934 ± 314 | 2704 ± 162 | 2698 ± 166 |
| first_dead | 1033 ± 204 | 781 ± 114 | 782 ± 114 |
| caught_share | 0.9483 ± 0.0210 | 0.9560 ± 0.0086 | 0.9560 ± 0.0086 |
| error_temperature | 2.88 ± 0.24 | 0.81 ± 0.01 | 0.81 ± 0.01 |
| error_moisture | 5.67 ± 0.77 | 2.26 ± 0.03 | 2.26 ± 0.03 |
| error_humidity | 6.74 ± 0.59 | 2.26 ± 0.02 | 2.26 ± 0.02 |
| send_rate | 0.5093 ± 0.0395 | 0.3543 ± 0.0042 | 0.3542 ± 0.0042 |
| holds real limits | no: caught_share, error_temperature, error_moisture, error_humidity | yes | yes |
| capped runs | 0 of 20 | 0 of 20 | 0 of 20 |

## Scenario many_noisy

| Metric | Paper's protocol | Plain | Hesitant |
|---|---|---|---|
| covered_rounds | 1739 ± 208 | 1960 ± 119 | 2111 ± 109 |
| first_dead | 860 ± 152 | 659 ± 88 | 731 ± 95 |
| caught_share | 0.9490 ± 0.0201 | 0.9618 ± 0.0082 | 0.9608 ± 0.0084 |
| error_temperature | 2.55 ± 0.20 | 1.15 ± 0.01 | 1.17 ± 0.01 |
| error_moisture | 5.25 ± 0.45 | 3.36 ± 0.03 | 3.43 ± 0.03 |
| error_humidity | 6.35 ± 0.44 | 3.36 ± 0.03 | 2.67 ± 0.02 |
| send_rate | 0.5712 ± 0.0383 | 0.4615 ± 0.0061 | 0.4397 ± 0.0057 |
| holds real limits | no: caught_share, error_temperature, error_moisture, error_humidity | yes | yes |
| capped runs | 0 of 20 | 0 of 20 | 0 of 20 |

## Scenario few_very_noisy

| Metric | Paper's protocol | Plain | Hesitant |
|---|---|---|---|
| covered_rounds | 1730 ± 200 | 2567 ± 175 | 2650 ± 168 |
| first_dead | 738 ± 97 | 633 ± 80 | 732 ± 108 |
| caught_share | 0.9486 ± 0.0187 | 0.9552 ± 0.0089 | 0.9509 ± 0.0089 |
| error_temperature | 2.83 ± 0.22 | 1.23 ± 0.02 | 0.99 ± 0.01 |
| error_moisture | 6.22 ± 0.65 | 3.57 ± 0.06 | 3.71 ± 0.05 |
| error_humidity | 7.02 ± 0.52 | 3.57 ± 0.06 | 2.83 ± 0.03 |
| send_rate | 0.5719 ± 0.0412 | 0.3707 ± 0.0051 | 0.3589 ± 0.0044 |
| holds real limits | no: caught_share, error_temperature, error_moisture, error_humidity | yes | yes |
| capped runs | 0 of 20 | 0 of 20 | 0 of 20 |
