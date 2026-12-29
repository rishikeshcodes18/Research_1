# Final runs

Main field, 20 test seeds, weather source friend. Cells are mean ± standard deviation. Limits are checked on the mean over the test seeds: caught_share at least 0.95, errors (temperature, moisture, humidity) at most 2, 5, 5.

Sending settings used:

- plain: mild_limits (3.7, 15.4, 11.1), timer_rounds 65, window 4
- hesitant: mild_limits (4.3, 13.5, 12.6), timer_rounds 86, noise_factor 0.67, max_window 10

## Scenario some_noisy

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

## Scenario good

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
