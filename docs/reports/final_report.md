# Threshold-triggered sending in a farm sensor network: what a noise-aware rule adds, and a flag fault that hid most of the gain

Draft of 2026-12-29. Author names are still to be added. This paper was written from scratch. It replaces no earlier report.

## Abstract

Sensor nodes on a farm run on batteries, and every packet costs energy. We rebuilt the protocol of Maurya and Jain (2016) in a simulator and asked whether a node that measures its own sensor noise can send less without missing events. Our simulator reproduces the four published numbers of the 2016 paper within 5.3%.

We then tested the rules on a 200 m field with 400 nodes, 40 new random seeds and four levels of sensor noise. The rules as built keep the field covered 15% to 95% longer than the 2016 protocol. Noise awareness adds 0% to 7% on top.

While checking these results we found a fault in our own design. A node keeps one flag for three limits. When the soil is already dry, a new heat event does not change the flag, so the node stays silent. This caused 79% to 87% of all events that our tuned rules missed. With one flag for each quantity, the tuned rule without noise awareness covers the field 4.3 to 6.4 times as long as the 2016 protocol. It still catches at least 96.7% of events and holds every error limit in all four noise levels.

At an equal share of caught events, noise awareness changes coverage by -7% to +11%, depending on the setting. It delays the first battery death by 12% to 74% when some sensors are noisy and the rules are tuned. One noise-aware setting, tuned to a stricter target, holds every limit in all four noise levels. Against the plain rule it covers 3% less with good sensors and 2%, 20% and 18% more in the three noisy scenarios. A final run on 40 unused seeds confirms this. The plain rule passes in more of the other weathers we tried. The DEEC routing protocol covers the field about 11% longer than the region routing of the 2016 paper.

All results come from simulated weather, a radio that never loses a packet and nodes that use no energy while asleep. In our tests the new rules fail the 95% target at 1% to 5% packet loss. A sleep current of 1 µA would remove most of the gain. The results show which sending rule is better inside this model. They do not predict battery life on a real farm.

## 1. Introduction

A farm sensor network measures temperature, soil moisture and air humidity at many points and sends the values to a base station. Each packet costs battery. A node can save energy by sending only when something changes. The risk is that it stays silent during an event the farmer needs to know about.

Maurya and Jain [1] proposed a protocol for this. Their field has nine regions, and fuzzy logic picks a cluster head in eight of them. A node sends when a crop limit is crossed, when a reading changes enough, or when a timer runs out.

Cheap sensors differ in noise. A noisy sensor crosses a limit by chance, so it sends often and drains first. Our idea was to let each node estimate its own noise and average more readings when it is unsure. We named this the hesitant rule.

We ask five questions:

1. Can we reproduce the results of the 2016 paper?
2. How much longer do our sending rules keep the field covered?
3. How much of that gain comes from hesitation?
4. Is the region routing of the 2016 paper better than LEACH and DEEC?
5. Do the answers hold when the weather, the noise, the radio or the energy model changes?

What this paper contributes:

- A simulator that matches the 2016 paper and corrects two errors in its printed formulas.
- A fault in send-once rules with a shared flag, its cause, its size and a small fix.
- A comparison of hesitation at an equal share of caught events, which the earlier comparison in this project lacked.
- A list of what went wrong in this research, with a judgement on each point: can it be fixed, and is it worth fixing.

## 2. Related work

LEACH [2] rotates the cluster head role at random so that no node drains first. DEEC [3] gives nodes with more energy a higher chance to lead, which suits networks with mixed batteries. We compare against both.

TEEN [4] is the closest earlier idea for the sending rule. It uses a hard limit and a minimum change to decide when to send. Send-on-delta sampling [5] sends when the value has moved by a fixed amount. Our plain rule combines a crop limit, a minimum change and a timer, so it belongs to this family. We did not run TEEN as a separate protocol.

The word hesitation comes from fuzzy set theory. Atanassov [6] adds a hesitation degree to the membership and non-membership of an element. Torra's hesitant fuzzy sets [7] are a different concept: they allow several possible membership values. Our rule uses the first one. Section 8.3 explains why this matters for the title of any later paper.

Jawad et al. [8] review energy saving in farm sensor networks. Kotz et al. [9] show that common radio assumptions in simulators, such as perfect links, do not match measurements.

For this draft we read the abstracts and listings of references 2 to 12, not the full papers. For reference 1 we relied on our design notes. The full papers must be read before submission.

## 3. System model

### 3.1 Network

| Item | Match field | Main field |
|---|---|---|
| Side | 100 m | 200 m |
| Nodes | 100 | 400 |
| Total battery | 56.4 J | 225.6 J |
| Used for | matching the 2016 paper | every other result |

The base station stands in the centre. Four outer regions, four middle regions and one inner region divide the field. Outer nodes have 0.6 J, middle nodes 0.9 J and inner nodes 0.3 J. Their sensing ranges are 15, 20 and 5 m. The ranges are our first guess.

One round is 15 minutes, so 96 rounds are one day.

### 3.2 Energy

We use the first-order radio model with the constants of the 2016 paper. A packet has 4000 bits. The electronics use 50 nJ per bit, and merging data uses 5 nJ per bit. The amplifier cost grows with the square of the distance up to 87.7 m and with the fourth power beyond that.

A cluster head pays for every packet it receives. The printed Eq. (1) of the 2016 paper leaves this out, but its published lifetimes are impossible without it. Sensing, sleeping and computing cost nothing in the base model. Section 7.8 tests this assumption.

### 3.3 Cluster heads and routes

In every round each outer and middle region picks one head. The choice uses three distance classes and three energy classes, as in the 2016 paper. Outer heads pass data to a middle head, and middle heads send to the base station. Inner nodes send straight to the base station. We call this the regions router.

Heads can forward in two ways. With `own_trigger` a head forwards only when its own reading triggers a packet. The 2016 paper works this way, and data received in other rounds is lost. With `always` a head forwards whatever it receives. All our own rules use `always`.

### 3.4 Weather and sensors

The weather is simulated. Temperature follows a daily wave with a random drift. Soil dries faster when it is hot, and watering starts at about 18.7% soil moisture. Air humidity falls as temperature rises.

Each reading is the true value plus random noise. A share of the nodes has bad sensors with a higher noise level.

| Scenario | Share of bad sensors | Their noise |
|---|---|---|
| good | 0% | normal |
| some_noisy | 30% | 3 times |
| many_noisy | 50% | 4 times |
| few_very_noisy | 30% | 6 times |

## 4. Sending rules

The crop limits are fixed: temperature at or above 35 °C, soil moisture at or below 30%, air humidity at or below 30%. Every round each node takes a reading, averages its last m readings and sends if one of three conditions holds:

- Limit. A crop limit is crossed.
- Change. The average differs from the last sent value by at least the mild limit.
- Timer. The last packet is too old.

| Rule | Readings averaged, m | While a limit stays crossed | Mild limits and timer |
|---|---|---|---|
| Every round | 1 | sends every round | not used |
| Paper | 1 | sends every round | 4 °C, 10%, 10%, 5 rounds |
| Plain | fixed, tuned | sends once | tuned |
| Hesitant | 1 + floor(π · M + 0.5) | sends once | tuned |

The hesitation degree is π = κ · s · √2 / (κ · s · √2 + T). Here s is the node's own noise estimate, T is the mild limit, and κ and M are tuned. A node with a quiet sensor gets a small π and a short average.

Sending once needs a memory of the last state. The node stores whether its last packet reported a crossed limit, and it sends when that state changes. We compare two versions:

- **One flag.** The flag is true when any of the three limits is crossed. This is what our repository does today.
- **Three flags.** Each quantity has its own flag, and a change in any of them triggers a packet. This is the fix tested here.

A packet always carries all three values, so three flags add no bits to it.

## 5. Metrics

- `covered_rounds` is the headline number. It is the round when living nodes sense less than 90% of the field.
- `caught_share` is the share of events that the base station knows about within 4 rounds, which is one hour. An event starts when a true value crosses a crop limit after at least 8 rounds without crossing. Each quantity counts separately.
- The three errors are the root mean square difference between the base station's record and the true value.
- `first_dead` is the round in which the first battery runs out.
- `send_rate` is the share of living node-rounds in which a node decides to send.
- `alarm_precision` measures false alarms. It is higher when more of the reported limit crossings are real.

A setting is valid when `caught_share` is at least 0.95 and the errors stay within 2 °C, 5% and 5%. We check the mean over the seeds.

## 6. Method

### 6.1 Seeds

| Seeds | Used for |
|---|---|
| 1 to 20 | matching the 2016 paper |
| 101 to 112 | tuning |
| 1001 to 1020 | earlier results in this project |
| 2001 to 2040 | checking the match |
| 3001 to 3040 | the new results in this paper |
| 4001 to 4040 | one final check of the two recommended settings, section 7.5 |

The seeds 1001 to 1020 were looked at many times while the rules changed. We therefore ran everything again on new seeds. All protocols see the same weather, node positions and sensor noise for the same seed.

### 6.2 Tuning

Both rules get the same number of trials on 12 tuning seeds in `some_noisy`. The score is `covered_rounds` when all tuning limits hold, and negative otherwise. Tuning uses stricter limits than the final check: a caught share of 0.96 and errors of 1.9 °C, 4.75% and 4.75%.

The main search uses Optuna [10] with 300 trials for each rule. After 250 trials each rule also tries the best limits of the other. The genetic algorithm uses DEAP with a population of 40 over 40 generations, which is 1560 scored settings for each rule.

### 6.3 Statistics

Tables show the mean and the standard deviation over seeds. Percent changes compare two means on the same seeds. Square brackets hold a 95% interval from 3,000 to 10,000 bootstrap resamples of the seeds. Where we quote p-values, they come from a two-sided Wilcoxon signed-rank test with Holm correction over the four scenarios.

### 6.4 What ran where

The repository code in `wsnsim/` was not changed. We ran its full test suite, its baseline match and its rule comparison.

All new experiments ran in a scratch copy of the simulator with extra switches: three flags, packet loss, sleep energy and a full version of DEEC. With the switches off, the copy gave the same result as the original in 10 mixed runs, in all 29 columns that we compared. We then made the copy faster and checked it again in 16 runs and 45 columns. The faster copy also reproduces the two tuning scores of the repository, 2811.5 and 2814.67. The genetic algorithm ran in this faster copy.

## 7. Results

### 7.1 The match with the 2016 paper

Match field, paper rule, median over seeds.

| Metric | 2016 paper | Ours, seeds 1 to 20 | Off | Ours, seeds 2001 to 2040 | Off |
|---|---|---|---|---|---|
| first_dead | 1408 | 1408.5 | 0.0% | 1489.5 | 5.8% |
| half_dead | 3211 | 3096 | 3.6% | 3216 | 0.2% |
| all_dead | 7878 | 7969.5 | 1.2% | 8473 | 7.6% |
| packets to base station | 63090 | 66457.5 | 5.3% | 66880.5 | 6.0% |

All values lie within our 10% tolerance. The rerun gave exactly the numbers saved earlier. Six weather values were tuned to reach four target numbers, so this match shows that the simulator can behave like the paper. It does not show that the weather is right. Section 7.10 returns to this.

### 7.2 All sending rules

Regions router, 40 new seeds. Each cell shows `covered_rounds` as mean ± standard deviation, then `caught_share`. A star marks a setting that breaks at least one limit.

| Protocol | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Paper, own_trigger | 1920 ± 375, 0.9515 * | 1856 ± 337, 0.9492 * | 1695 ± 235, 0.9481 * | 1685 ± 249, 0.9470 * |
| Paper, always | 1885 ± 354, 0.9978 | 1829 ± 314, 0.9965 | 1679 ± 228, 0.9936 | 1673 ± 241, 0.9944 |
| Paper limits, sent once, one flag | 4189 ± 193, 0.9384 * | 3638 ± 191, 0.9408 * | 2726 ± 153, 0.9502 | 2959 ± 223, 0.9466 * |
| Paper limits, sent once, three flags | 4013 ± 215, 0.9924 | 3450 ± 212, 0.9912 | 2621 ± 172, 0.9897 | 2870 ± 213, 0.9903 |
| Plain, tuned, one flag | 3749 ± 158, 0.9502 | 2712 ± 190, 0.9577 | 1951 ± 131, 0.9633 | 2616 ± 185, 0.9567 |
| Hesitant, tuned, one flag | 3749 ± 158, 0.9502 | 2713 ± 191, 0.9577 | 2091 ± 125, 0.9620 | 2680 ± 188, 0.9523 |
| **Plain, tuned, three flags** | **12283 ± 1292, 0.9758** | **9864 ± 1015, 0.9719** | **7278 ± 733, 0.9667** | **7711 ± 686, 0.9699** |
| Hesitant, tuned, three flags | 11865 ± 1225, 0.9758 | 10779 ± 1074, 0.9584 | 9660 ± 886, 0.9325 * | 9819 ± 961, 0.9363 * |

Of these eight rows, the tuned plain rule with three flags covers most among those that hold every limit in all four scenarios. Section 7.5 adds a hesitant setting that also holds them. Appendix A lists all metrics.

The steps between the rows show where the gain comes from. Each cell is the change in `covered_rounds`.

| Step | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Forward always, paper rule | -1.8% [-2.5, -1.1] | -1.4% [-2.3, -0.5] | -1.0% [-1.5, -0.4] | -0.7% [-1.5, +0.2] |
| Send once, one flag, against paper with always | +122% [+111, +136] | +99% [+89, +110] | +62% [+56, +70] | +77% [+70, +85] |
| Three flags at the same limits | -4.2% [-5.3, -3.2] | -5.2% [-6.4, -4.0] | -3.8% [-5.0, -2.8] | -3.0% [-3.9, -2.1] |
| Three flags after tuning, plain rule | +228% [+218, +237] | +264% [+254, +274] | +273% [+263, +283] | +195% [+189, +201] |
| Tuned plain, three flags, against the 2016 protocol | +540% [+517, +565] | +431% [+414, +451] | +329% [+319, +341] | +358% [+344, +373] |

Four things follow:

- Forwarding always costs up to 2% of coverage. It raises the caught share by more than 4.5 points and brings all three errors inside their limits.
- Sending once is the first large gain.
- At the same limits, three flags cost 3% to 5% of coverage and catch 4.0 to 5.4 points more events.
- Those extra caught events are what tuning needs. It can then choose wide mild limits and a long timer, and coverage rises to 2.9 to 3.7 times that of the tuned rule with one flag.

### 7.3 The rules as built

This repeats the comparison that our repository reports today, on new seeds and with one flag.

| Hesitant against | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| the 2016 protocol | +95% [+84, +108] | +46% [+38, +55] | +23% [+18, +29] | +59% [+52, +66] |
| the plain rule | 0.0% [0.0, 0.0] | 0.0% [-0.1, +0.1] | +7.1% [+6.3, +8.0] | +2.4% [+1.6, +3.2] |

The earlier report gave +7.7% and +3.2% for the two last cells of the lower row, so that result holds on new seeds. With good sensors and in the tuning scenario, hesitation does nothing. The Holm-corrected p-value is 1 there, and below 0.0001 in the two noisier scenarios.

**A simple timer comes close.** We also ran a control in which nodes ignore changes. They send every 3 rounds and when the flag changes. This control uses one flag, like the tuned rules.

| Rule, 20 seeds | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Timer of 3 rounds, one flag | 2789, 0.9732 | 2712, 0.9664 | 2588, 0.9586 | 2632, 0.9617 |
| Hesitant, tuned, one flag | 3764, 0.9489 * | 2741, 0.9569 | 2111, 0.9608 | 2715, 0.9514 |
| Change of the timer against hesitant | -26% [-27, -25] | -1.0% [-3.4, +1.3] | +23% [+21, +25] | -3.1% [-5.1, -1.1] |

The timer holds every limit in all scenarios. In `many_noisy` it beats our tuned rule by 23%. In `some_noisy` the two cannot be told apart, and the first battery dies at round 1539 instead of 822. Our search could not find this setting, because the shortest timer in its range is 5 rounds.

We ran this control after we had found the flag fault. It confirms that the rules as built are weak.

### 7.4 The flag fault

Soil moisture stays below the 30% crop limit for long periods, because watering starts only at about 18.7%. During that time the single flag is already true. When the temperature then crosses 35 °C, the flag does not change and the node sends nothing.

We split every missed event by cause. Masked means that another quantity had already set the flag.

| Tuned rule with one flag | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Plain, masked share of all misses | 87% | 84% | 80% | 83% |
| Hesitant, masked share of all misses | 87% | 84% | 80% | 79% |

In `some_noisy` the plain rule misses these events in an average run:

| Quantity | Masked | Other causes |
|---|---|---|
| Temperature | 130.3 | 14.3 |
| Soil moisture | 99.6 | 42.0 |
| Air humidity | 68.0 | 0.0 |

The fault also misled the tuner. The tuner could not remove the cause, so it regained caught events by sending more packets. It chose a mild limit of 1.50 °C for temperature, the lowest value allowed, and 3.45% for humidity. With three flags it chose 4.20 °C and 11.7%.

| Tuned value | Plain, one flag | Hesitant, one flag | Plain, three flags | Hesitant, three flags |
|---|---|---|---|---|
| Mild limit, temperature | 1.50 °C | 1.50 °C | 4.20 °C | 3.94 °C |
| Mild limit, moisture | 17.1% | 17.1% | 13.9% | 14.8% |
| Mild limit, humidity | 3.45% | 3.45% | 11.7% | 11.5% |
| Timer, rounds | 70 | 70 | 94 | 54 |
| Readings averaged | 1 | 1 or 2 | 2 | up to 12 |
| κ | not used | 0.495 | not used | 0.649 |
| M | not used | 1 | not used | 11 |
| Share of rounds with a packet, some_noisy | 35.5% | 35.5% | 8.3% | 7.7% |

The change trigger is still useful after the fix. With three flags, two averaged readings and no change trigger, the longest timer we tested that holds all limits in `some_noisy` is 14 rounds. It covers 8225 rounds on 20 seeds, against 9851 for the tuned plain rule.

False alarms fall as well. In `some_noisy`, `alarm_precision` is 0.738 for the 2016 protocol, 0.929 for the plain rule with one flag and 0.947 with three flags. This project had not measured false alarms before.

### 7.5 Does hesitation help?

The table in section 7.2 seems to say yes: with three flags, hesitation covers 9% more rounds in `some_noisy`, 33% more in `many_noisy` and 27% more in `few_very_noisy`. It also catches 1.4 to 3.4 points fewer events and breaks the 95% limit in the last two. A plain rule can also trade caught events for coverage. A fair test compares the two at the same caught share.

**Test A, same limits and timer.** Every rule uses mild limits of 4 °C, 14% and 11.5% and a timer of 85 rounds. The plain rule averages 1 to 6 readings. The hesitant rule uses 14 combinations of κ and M. We draw a line through the plain results and read off the coverage at the caught share of each hesitant setting. The table shows the range over all hesitant settings that have a caught share of at least 0.95 and lie on the plain line. We used 20 seeds.

| Scenario | Change in covered_rounds | Change in first_dead |
|---|---|---|
| good | -0.1% to +3.5% | -0.1% to +4.1% |
| some_noisy | -0.2% to +5.0% | +7.6% to +40.7% |
| many_noisy | -0.2% to +5.2% | +1.1% to +30.4% |
| few_very_noisy | -7.2% to +2.9% | +32.1% to +62.8% |

**Test B, tuned settings.** We took the best tuned setting of each rule at several targets for the caught share and ran them on 40 new seeds. The tuning was done in `some_noisy`. The plain line has three points here, so it is coarser than in test A. Hesitant settings below a caught share of 0.95 or outside the plain line are left out.

| Scenario | Caught share of the hesitant setting | Change in covered_rounds | Change in first_dead |
|---|---|---|---|
| good | 0.9749 | -3.8% [-4.3, -3.2] | -3.1% [-3.7, -2.5] |
| good | 0.9758 | -2.5% [-3.1, -1.9] | -2.0% [-2.5, -1.5] |
| good | 0.9766 | -1.6% [-2.2, -1.1] | -1.1% [-1.8, -0.4] |
| good | 0.9885 | +5.7% [+4.7, +6.7] | +6.2% [+4.0, +8.7] |
| some_noisy | 0.9528 | +0.6% [-0.3, +1.5] | +14.9% [+11.2, +19.0] |
| some_noisy | 0.9586 | +1.7% [+0.7, +2.6] | +18.2% [+15.3, +21.5] |
| some_noisy | 0.9687 | +0.5% [-0.1, +1.1] | +12.1% [+9.5, +14.8] |
| some_noisy | 0.9792 | +4.5% [+3.0, +6.0] | +32.9% [+28.7, +37.2] |
| some_noisy | 0.9844 | +4.6% [+3.1, +6.0] | +39.5% [+35.4, +43.6] |
| many_noisy | 0.9516 | +6.7% [+5.8, +7.6] | +17.1% [+15.2, +18.8] |
| many_noisy | 0.9639 | +4.3% [+2.8, +5.7] | +23.4% [+19.3, +27.9] |
| many_noisy | 0.9753 | +10.7% [+8.6, +12.8] | +31.8% [+28.6, +35.1] |
| few_very_noisy | 0.9536 | +6.6% [+5.3, +7.9] | +47.3% [+41.2, +53.7] |
| few_very_noisy | 0.9695 | +1.2% [-0.3, +2.9] | +66.9% [+58.7, +75.1] |
| few_very_noisy | 0.9824 | +1.6% [-0.2, +3.4] | +56.9% [+52.2, +61.8] |

**Test C, tuned in the noisy scenario itself.** Test B uses settings that were tuned in `some_noisy`. Here we tuned both rules again inside each of the two noisier scenarios, with 400 trials for each rule. We compare with the best plain result of all plain settings we have for that scenario. 40 new seeds.

| Scenario | Caught share of the hesitant setting | Change in covered_rounds | Change in first_dead |
|---|---|---|---|
| many_noisy | 0.9513 | +7.7% [+6.9, +8.5] | +17.7% [+15.6, +19.9] |
| many_noisy | 0.9628 | +3.3% [+1.8, +4.7] | +22.8% [+19.1, +26.4] |
| many_noisy | 0.9705 | +4.5% [+1.8, +7.2] | +25.0% [+21.1, +28.9] |
| many_noisy | 0.9817 | +10.3% [+8.2, +12.5] | +24.8% [+20.6, +29.0] |
| few_very_noisy | 0.9553 | +4.6% [+3.5, +5.7] | +36.4% [+32.5, +40.4] |
| few_very_noisy | 0.9609 | -0.2% [-1.0, +0.7] | +25.2% [+22.8, +27.7] |
| few_very_noisy | 0.9724 | -5.1% [-8.1, -2.2] | +65.6% [+57.5, +74.0] |
| few_very_noisy | 0.9810 | +4.2% [+2.0, +6.3] | +74.3% [+66.8, +82.0] |

**The best valid setting.** A user who only needs 95% of events has no use for a higher share. The table takes, for each scenario, the setting of each rule with the highest coverage that holds every limit. It chooses from 6 to 8 plain and 8 to 12 hesitant settings on the same 40 seeds, so it favours the hesitant rule a little.

| Scenario | Plain | Hesitant | Change |
|---|---|---|---|
| good | 13249, 0.9576 | 11972, 0.9758 | -9.6% [-10.3, -9.1] |
| some_noisy | 11116, 0.9501 | 11029, 0.9528 | -0.8% [-1.5, -0.1] |
| many_noisy | 7393, 0.9667 | 8911, 0.9513 | +20.5% [+19.2, +21.9] |
| few_very_noisy | 7711, 0.9699 | 9075, 0.9536 | +17.7% [+16.3, +19.1] |

**One setting for all scenarios.** A real network has one setting and unknown sensors. The hesitant winners of the normal tuning fail in the two noisiest scenarios. The hesitant setting that was tuned in `some_noisy` to a caught share of 0.97, instead of 0.96, holds every limit in all four. The plain settings that hold every limit everywhere all cover about as much as the tuned plain rule of section 7.2, so we compare with that one. 40 new seeds.

| Scenario | Plain | Hesitant, target 0.97 | Change in covered_rounds | Change in first_dead |
|---|---|---|---|---|
| good | 12283, 0.9758 | 11912, 0.9766 | -3.0% [-3.6, -2.5] | -2.6% [-3.3, -1.9] |
| some_noisy | 9864, 0.9719 | 10101, 0.9687 | +2.4% [+1.8, +3.0] | +17.5% [+14.3, +20.7] |
| many_noisy | 7278, 0.9667 | 8759, 0.9516 | +20.3% [+19.1, +21.6] | +42.8% [+38.6, +47.0] |
| few_very_noisy | 7711, 0.9699 | 9075, 0.9536 | +17.7% [+16.4, +19.1] | +95.0% [+86.7, +103.9] |

This setting covers 5.2 to 6.2 times as many rounds as the 2016 protocol. Its Holm-corrected p-values against the plain rule are below 0.0001 in all four scenarios. The coverage gain in the two noisiest scenarios comes with 1.5 to 1.6 points fewer caught events.

We picked the target of 0.97 after seeing these seeds. We therefore ran the 2016 protocol and both settings once more on 40 seeds that nothing had used before, 4001 to 4040.

| Seeds 4001 to 4040 | good | some_noisy | many_noisy | few_very_noisy |
|---|---|---|---|---|
| Paper, own_trigger | 1916, 0.9516 * | 1861, 0.9489 * | 1675, 0.9487 * | 1675, 0.9480 * |
| Plain, three flags | 12170, 0.9766 | 9939, 0.9730 | 7278, 0.9686 | 7859, 0.9719 |
| Hesitant, three flags, target 0.97 | 11859, 0.9774 | 10177, 0.9698 | 8744, 0.9534 | 9132, 0.9555 |
| Hesitant against plain, covered_rounds | -2.6% [-2.9, -2.2] | +2.4% [+1.7, +3.1] | +20.1% [+18.8, +21.5] | +16.2% [+14.7, +17.8] |
| Hesitant against plain, first_dead | -2.5% [-3.4, -1.5] | +13.8% [+11.1, +16.9] | +42.4% [+38.2, +46.9] | +92.8% [+86.9, +98.7] |

Both settings hold every limit again. The plain rule covers 4.3 to 6.4 times as many rounds as the 2016 protocol, the same range as before, and the hesitant setting 5.2 to 6.2 times.

What this shows:

- At an equal caught share, hesitation changes coverage by -7% to +11%. It gains more often than it loses when sensors are noisy. Most of the 33% of section 7.2 came from accepting more missed events.
- Hesitation delays the first battery death in every tuned noisy setting we tested, by 12% to 74%. Noisy nodes send more by mistake and drain first. Longer averages on those nodes make the battery use more even.
- Part of the tuned gain is a rounding effect. The plain rule can only average whole numbers of readings. In `some_noisy`, 2 readings give a caught share of about 0.974 on the tuning seeds and 3 readings give about 0.954. The target of 0.96 lies between them, so the plain rule must use 2 and gives coverage away. The hesitant rule has settings in between. The same effect explains most of the 20% and 18% gains in the last two tables.
- The scenario `good` has no bad sensors, yet the change there reaches +3.5% in test A. So a difference of that size does not prove that adapting to noise helps. It can come from the different averages that the rule gives to the three quantities, or from the straight line between two plain points.

### 7.6 Routing

Every router uses the same sending rule in each column. 20 new seeds, `covered_rounds`.

| Router | Every round, some_noisy | Hesitant, one flag, some_noisy | Plain, three flags, some_noisy | Hesitant, three flags, some_noisy | Plain, three flags, good |
|---|---|---|---|---|---|
| regions | 1026 ± 35 | 2741 ± 187 | 9851 ± 1157 | 10667 ± 1172 | 12119 ± 1314 |
| direct, no cluster heads | 708 ± 27 | 2468 ± 161 | 9128 ± 1056 | 9173 ± 957 | 10182 ± 1109 |
| LEACH | 1292 ± 11 | 3462 ± 102 | 9984 ± 883 | 10362 ± 874 | 11516 ± 1035 |
| DEEC, simplified | 1400 ± 15 | 3597 ± 93 | 11124 ± 877 | 11834 ± 879 | 13305 ± 1104 |
| DEEC, full | 1417 ± 12 | 3489 ± 86 | 10877 ± 676 | 11655 ± 761 | 13096 ± 914 |

All of these hold every limit.

- DEEC beats the regions router in every column. The lead shrinks from 36% when nodes send every round to 31% with the hesitant rule and one flag, and to 11% [+9, +13] with three flags.
- LEACH leads the regions router by 26% with one flag. With three flags the two are close: +1.4% [-0.6, +3.6] with the plain rule and -2.9% [-4.5, -1.0] with the hesitant rule.
- Three flags help every router. The plain rule with three flags covers 2.9 to 3.7 times as many rounds as the hesitant rule with one flag.
- The simplified DEEC in our repository and the full version with three battery sizes differ by 1% to 3%.
- The regions router leaves 26% of all battery energy unused when coverage ends, with the hesitant rule and three flags. LEACH leaves 22%, DEEC 8% and full DEEC 5%.

The share of nodes that lead a cluster was a guess of 5% in our repository. We tried six values between 1% and 12%. With three flags, 3% is best for LEACH with 10754 rounds and for DEEC with 12239 rounds. That is 0.8% and 14.7% more than the regions router. With one flag, 5% is best.

### 7.7 Packet loss

Every hop loses a packet with the given chance. `some_noisy`, 20 new seeds. Each cell shows `caught_share`, and a star marks a broken limit.

| Loss per hop | Paper, own_trigger | Paper, always | Plain, one flag | Plain, three flags | Hesitant, three flags |
|---|---|---|---|---|---|
| 0% | 0.9544 * | 0.9965 | 0.9569 | 0.9739 | 0.9604 |
| 1% | 0.9521 * | 0.9961 | 0.9507 | 0.9601 | 0.9460 * |
| 5% | 0.9420 * | 0.9939 | 0.9222 * | 0.9070 * | 0.8899 * |
| 10% | 0.9276 * | 0.9898 | 0.8842 * | 0.8446 * | 0.8269 * |
| 20% | 0.8928 * | 0.9715 | 0.8007 * | 0.7357 * | 0.7142 * |

The hesitant setting with the target of 0.97 reaches 0.9565 at 1% loss and holds every limit there. At 5% loss it falls to 0.9017.

The rules that save the most packets suffer most, because each event gets one packet. The paper rule with `always` holds every limit even at 20% loss, because it repeats the packet every round. A send-once rule needs an acknowledgement and a repeat before anyone uses it on a real radio. We did not test that repair.

### 7.8 Energy while asleep

The base model charges nothing for sleeping. Here every living node pays a fixed cost each round. `some_noisy`, 20 new seeds, `covered_rounds`.

| Cost per round | Paper, own_trigger | Hesitant, one flag | Plain, three flags | Hesitant, three flags | Plain, three flags, against paper |
|---|---|---|---|---|---|
| 0 J | 1809 | 2741 | 9851 | 10667 | 5.4 times |
| 0.000001 J | 1807 | 2725 | 9709 | 10555 | 5.4 times |
| 0.00001 J | 1760 | 2623 | 8569 | 9203 | 4.9 times |
| 0.00003 J | 1666 | 2427 | 6737 | 7125 | 4.0 times |
| 0.0001 J | 1419 | 1915 | 3897 | 4042 | 2.7 times |
| 0.001 J | 482 | 517 | 582 | 582 | 1.2 times |

A real node lies beyond the end of this table. If we assume a sleep current of 1 µA at 3 V, one round of 15 minutes costs 0.0027 J. A battery of 0.3 J would then last 111 rounds, about 28 hours, without sending anything. One packet over 30 m costs 0.000236 J in this model, so one round of sleep costs as much as 11 packets.

The batteries of the 2016 paper are also far from real ones. Two AA cells with 2500 mAh at 3 V hold about 27,000 J, which is 90,000 times 0.3 J. Small batteries keep simulations short. That is harmless while only packets cost energy. It is wrong once time costs energy too. A larger battery alone does not repair this, because sleep would still cost more than sending.

### 7.9 Noise and sensing range

30% of the sensors are bad, and we raise their noise. Three flags, settings tuned at factor 3, 20 new seeds. A star marks a broken limit.

| Noise factor | Plain, covered_rounds | Plain, caught_share | Hesitant, covered_rounds | Hesitant, caught_share |
|---|---|---|---|---|
| 1 | 12119 | 0.9776 | 11757 | 0.9777 |
| 2 | 10754 | 0.9755 | 11189 | 0.9694 |
| 3 | 9851 | 0.9739 | 10667 | 0.9604 |
| 4 | 8958 | 0.9725 | 10357 | 0.9527 |
| 5 | 8253 | 0.9719 | 10056 | 0.9419 * |
| 6 | 7755 | 0.9717 | 9759 | 0.9383 * |
| 8 | 7078 * | 0.9716 | 9325 | 0.9297 * |
| 10 | 6846 * | 0.9718 | 8971 | 0.9234 * |

The two rules fail in different ways. The plain rule keeps its caught share and loses coverage. From factor 8 its temperature and humidity errors break their limits. The hesitant rule keeps its coverage and loses events, because long averages react late. For a farmer the second failure is worse, because a missed event leaves no trace in the data.

The sensing ranges are a guess, so we scaled them by 0.75, 1, 1.25 and 1.5. The coverage of the plain rule with three flags goes from 7732 to 11913 rounds and that of the 2016 protocol from 1447 to 2271. The order of the rules with three flags, one flag and the paper rule does not change.

### 7.10 Other weather

We searched for weather settings that also match the 2016 paper within 10%. Of 1000 settings tried, 894 pass. The search moves towards good settings, so 89% is not the chance of a random hit. It does show that the match does not fix the weather. Passing settings have a daily swing between 4.0 and 7.8 °C, watering levels between 15.7% and 20.7%, and a sensor noise factor between 0.52 and 1.44. The packets to the base station are 5.3% to 5.9% off in all ten settings we picked.

We picked ten passing settings that lie far apart and ran the rules there without tuning them again. 20 new seeds.

| Over ten weathers | some_noisy | many_noisy |
|---|---|---|
| Plain, three flags against one flag, covered_rounds | 3.3 to 4.2 times | 3.0 to 4.0 times |
| Plain, three flags against the 2016 protocol | 4.0 to 7.0 times | 3.0 to 5.7 times |
| Hesitant against plain, one flag | -0.1% to +4.4% | -0.1% to +11.5% |
| Lowest caught share, plain, three flags | 0.9594 | 0.9551 |
| Plain, three flags, holds every limit | in 9 of 10 | in 8 of 10 |
| Hesitant, three flags, holds every limit | in 5 of 10 | in 2 of 10 |
| Hesitant, three flags, target 0.97, holds every limit | in 8 of 10 | in 6 of 10 |
| Hesitant, target 0.97, against plain, three flags, covered_rounds | -14% to +16% | -3% to +48% |

The gain from three flags holds in every weather. The plain rule breaks only error limits, by at most 0.21 points. The hesitant rule is more sensitive to the weather it was tuned for. The stricter target helps, but the plain rule still passes more often.

### 7.11 How stable is the tuning?

We repeated the tuning with other searches. Scores are the mean `covered_rounds` on the tuning seeds. The last two columns show the winners in `some_noisy` on 40 new seeds.

| Flags | Search | Settings scored for each rule | Score, plain | Score, hesitant | New seeds, plain | New seeds, hesitant |
|---|---|---|---|---|---|---|
| one | Optuna, sampler seed 7 | 300 | 2812 | 2815 | 2712, 0.9577 | 2713, 0.9577 |
| one | Optuna, sampler seed 8 | 300 | 2845 | 2824 | 2800, 0.9571 | 2779, 0.9582 |
| one | Genetic algorithm | 1560 | 3313 | 3403 | 3261, 0.9548 | 3367, 0.9545 |
| three | Optuna, sampler seed 7 | 300 | 10063 | 11042 | 9864, 0.9719 | 10779, 0.9584 |
| three | Optuna, sampler seed 8 | 300 | 9868 | 11096 | 9651, 0.9719 | 10810, 0.9586 |
| three | Optuna, wider ranges | 300 | 9861 | 11056 | 9656, 0.9719 | 10777, 0.9593 |
| three | Genetic algorithm | 1560 | 10128 | 11083 | 9944, 0.9719 | 10722, 0.9635 |

- With three flags all searches agree. The plain scores differ by 2.7% and the hesitant scores by 0.5%. Wider ranges bring nothing.
- With one flag they do not agree. The genetic algorithm scores 18% higher for the plain rule than the Optuna search used in this project.
- The genetic algorithm drives the one-flag rules to the edges of the ranges. It picks a timer of 5 rounds, the shortest allowed, and mild limits for moisture and humidity of 17.9% and 23.0% for the plain rule, where the ranges end at 18% and 23%. The result is close to the simple timer of section 7.3.
- On the new seeds, the one-flag plain rule from the genetic algorithm covers 7% to 28% more than the one from Optuna, depending on the scenario. The tuned plain rule with three flags still covers 2.7 to 3.1 times as many rounds as that stronger rule.
- All four hesitant winners with three flags miss the caught share in `many_noisy` and `few_very_noisy`. All four plain winners hold the caught share in every scenario. The plain winner of the genetic algorithm breaks the humidity limit in `few_very_noisy` with 5.03%.

This was the first full run of the genetic algorithm in this project. It took 42 minutes with one flag and 38 minutes with three flags, on 7 processes and in the faster scratch copy, while other searches ran.

## 8. Discussion

### 8.1 Answers to the five questions

1. **Reproduction.** Yes, within 5.3%, after correcting two printed formulas. The match does not pin down the weather.
2. **Coverage.** The rules in our repository cover the field 15% to 95% longer than the 2016 protocol. With three flags the tuned plain rule reaches 4.3 to 6.4 times.
3. **Hesitation.** At an equal caught share it changes coverage by -7% to +11%. Its steady effect is a later first battery death when some sensors are noisy. With one setting for all scenarios it covers 16% to 20% more in the two noisiest ones and 3% less with good sensors.
4. **Routing.** DEEC is better than the regions router by about 11% with three flags. LEACH is about equal.
5. **Other conditions.** The gain from three flags holds across noise levels, sensing ranges and ten weathers. It does not survive packet loss without repeats, and sleep energy shrinks it.

### 8.2 What can be claimed

Supported by the data, inside this model:

- A send-once rule needs one flag for each quantity. In our tuned rules one shared flag causes 79% to 87% of all missed events.
- With three flags, a tuned rule with a limit, a change and a timer trigger covers the field at least 4.3 times as long as the 2016 protocol and catches more events.
- Noise-aware averaging delays the first death by 12% to 74% in noisy scenarios, at an equal caught share and with tuned settings.
- A noise-aware rule with three flags, tuned to a caught share of 0.97, covers 16% to 20% more than the plain rule in the two noisiest scenarios. It holds every limit in all four scenarios.
- The sending rule matters more than the router. Three flags give 2.9 to 3.7 times the coverage of our earlier tuned rules on all five routers. The best router adds about 11% to 15%.

Not supported:

- That hesitation is the main source of the gain.
- That hesitation helps when all sensors are good.
- That the regions router beats DEEC.
- Any statement in days or years of battery life.
- Any statement about a real field.

### 8.3 The name of the rule

The rule is called hesitant fuzzy in our documents. Two things are wrong with that name. The formula follows Atanassov's hesitation degree, which belongs to intuitionistic fuzzy sets, while hesitant fuzzy sets are Torra's concept. Also, the three fuzzy values for send, stay silent and wait never enter the decision. Only π does, and it only sets how many readings a node averages. A reviewer who knows fuzzy sets will raise both points. "Noise-adaptive averaging" describes what the code does.

## 9. What went wrong, and is it worth fixing

The table is roughly ordered by how much each point changes the conclusions. Effort means the size of the work: small is a change in one or two modules, medium is a new part of the model with new tuning, large needs new data or hardware.

| # | Problem | Fixable? | Effort | Worth fixing? |
|---|---|---|---|---|
| 1 | One flag for three quantities hides events | yes, tested here | small | **Yes, first.** It changes every result |
| 2 | Hesitation was compared at different caught shares | yes, done here | done | **Yes.** It changes the main claim |
| 3 | No simple timer was ever run as a control | yes, done here | done | **Yes.** A 3-round timer equals the tuned one-flag rules in some_noisy |
| 4 | No packet loss, no acknowledgement | yes | medium | **Yes.** The rules fail at 1% to 5% loss |
| 5 | Sleeping is free, and batteries are 90,000 times too small | yes | medium | **Yes**, before any claim about battery life |
| 6 | The weather is made up, and the match does not fix it | partly | large | **Yes**, before submission to a journal |
| 7 | The name hesitant fuzzy does not fit | yes | small | **Yes.** Reviewers who know fuzzy sets will object |
| 8 | Our routing loses to DEEC | yes, by using DEEC | small | **Use DEEC.** Improving the regions router is not worth it now |
| 9 | Tuning stops at the edge of the limits and uses one noise level | yes | small | **Yes**, with the next tuning |
| 10 | The search ranges exclude good values | yes | small | **Only for one flag.** With three flags wider ranges changed nothing |
| 11 | Test seeds were reused | yes, done here | done | **Yes.** The new seeds confirm the old numbers |
| 12 | False alarms were never measured | yes, done here | done | **Yes.** Keep the metric |
| 13 | The documented early stop is missing, and the code is slower than it could be | yes, tested here | small | **Yes**, it makes each tuning cheaper |
| 14 | LEACH and DEEC settings were guesses | yes, done here | done | **Yes** for the head share. The full DEEC changes little |
| 15 | Sensing ranges are guesses | partly | medium | **No**, not now. The order of the rules stays the same |
| 16 | Too many ways to run the same experiment | yes | small | **Low.** No wrong result found |

### 9.1 The shared flag

This is the largest problem in the research. The metric counts events for each quantity, but the rule reports a change of one combined state. The two never matched. It stayed hidden because the caught share stayed near 95%. The tuner paid for the lost events with extra packets, and the report showed only the final share.

The design document contained a hint. It says that an early rough test covered 6 to 7 times as many rounds as the 2016 protocol. The built rules gave 1.1 to 1.9 times. The earlier report listed this gap as a wording problem in the document. The rough test may have used separate flags, which would explain its number. Its code is not in the repository, so we cannot check.

The fix changes the node's memory from one flag to three and the comparison in one function. It adds no bits to a packet. It exists only in the scratch copy. To adopt it, the repository needs the change in `wsnsim/sending.py`, a new test with overlapping events, and new tuning. All tables in `docs/reports/hesitation_check.md` and `docs/reports/final_tables.md` must then be produced again.

### 9.2 Hesitation compared at different caught shares

Our comparison tuned each rule once and compared the two winners. Each winner sits at a different caught share, so the comparison mixes two effects. An earlier and weaker search gave gains of 6.4% and 25.3%. More tuning seeds and shared starting points corrected that, but the caught shares were still not equal.

The fix is the method of section 7.5. It is worth keeping for every later rule. The result is that the paper cannot present hesitation as the main source of the gain. It can present it as a second step that protects nodes with bad sensors and adds coverage when there are many of them.

### 9.3 Missing control rules

The check of the sending rules compared them only with the 2016 protocol and with each other. A timer of 3 rounds would have shown early that the tuned rules were weak. Each later comparison should include a timer-only rule and a rule that sends every round. TEEN should be added as a third.

### 9.4 The radio never fails

Section 7.7 shows that the best rules break the 95% limit at 1% loss with hesitation and at 5% without. The repair is known: the receiver confirms each packet, and the sender repeats it when no confirmation comes. This costs energy for the extra packets and for listening. The model needs that cost, and the rules need new tuning. Until then the paper must state that it assumes a perfect link layer.

### 9.5 Energy that is not counted

Section 7.8 shows that the gain depends on free sleeping. At 0.001 J each round, the best rule covers 1.2 times as many rounds as the 2016 protocol, not 5.4 times. The assumed real value is 2.7 times higher than that.

The fix needs three numbers from the data sheet of one real node: sleep current, cost of one measurement and cost of waking the radio. It also needs a real battery size. Runs then last much longer, so the simulator must skip quiet rounds or use a scaled battery with a scaled sleep cost. This is worth doing before any claim about farm use. It is not needed to compare sending rules inside the published model, because all rules get the same free sleep.

### 9.6 Weather without evidence

The weather generator of our project partner and our own stand-in give the same arrays, so they count as one source. Six weather values were tuned to match four numbers. Ten very different settings all pass.

The conclusions about three flags hold in all ten, so the risk is moderate. Two weaknesses remain. The formulas are the same in all ten, and real soil, wind and rain behave differently. Also, the size of the flag fault depends on how long the soil stays below 30%. If watering kept the soil above 30%, the fault should be much smaller. We did not test that. Measured data from a weather station and a few soil sensors would answer this. It is the most expensive fix here and the one a journal reviewer is most likely to ask for.

### 9.7 Routing

The regions router leaves about a quarter of the energy unused, because the regions are fixed and some drain earlier than others. DEEC spreads the work and leaves 5% to 8%. We could repair the regions router with a better split or with help between regions. We do not recommend it. DEEC already exists, works with the new sending rule and is 11% better, or 15% with a head share of 3%. The paper is stronger if the sending rule is its one contribution and works with every router.

### 9.8 Tuning

Four separate problems, all fixable in the next tuning:

- **One noise level.** Tuning looks only at `some_noisy`. Every hesitant winner with three flags fails in the two noisier scenarios. The score should use all four scenarios and require every limit in each of them. A stricter target of 0.97 is a simple first step, as section 7.5 shows.
- **Edges of the ranges.** The shortest timer allowed is 5 rounds, and a timer of 3 rounds was better in `many_noisy`. With one flag the winners sit on range limits. With three flags they do not, and wider ranges changed nothing. So this matters only while the shared flag stays.
- **A search that was too short.** With one flag, 300 trials miss settings that are 18% to 21% better. With three flags 300 trials are enough.
- **Speed.** `docs/design/engine.md` says that a tuning run stops when coverage falls below 90%. The code does not do this. The scratch copy does, and its loops need 2.5 to 2.8 times less processor time for the same results. Our rerun of `compare` also took 44 minutes instead of the 11 minutes noted earlier, because Windows slows down background programs. Run long searches in a visible window.

### 9.9 Mistakes found and fixed during the build

These no longer affect any result. They are listed because old reports still mention them.

- The first comparison of the two rules used 4 tuning seeds and separate searches. It showed gains of 6.4% and 25.3%. Much of that came from a weak search for the plain rule.
- The engine always used the paper rule, so the plain rule could not run. This was fixed before any comparison was run.
- The error metric left out each node's fixed offset. A review round fixed it.
- The small test of the tuner gave the two rules 3 and 4 trials. It was fixed before the real run.
- The 2016 paper prints Eq. (1) without the cost of receiving packets, and prints the distance formula the wrong way round compared with its Fig. 5. We follow the physics and the figure.

## 10. Future gaps

What this study cannot answer, in the order we would work on it:

1. **Lost packets.** How many repeats does the plain rule with three flags need to catch 95% of events at 5% and 10% loss, and how much coverage is left?
2. **Real energy.** What is the gain with the sleep current, measuring cost and battery of a real node?
3. **Real weather.** Does the flag fault appear in measured farm data, and how often do two crop limits overlap?
4. **Other kinds of bad sensors.** Our bad sensors only have more random noise. Real ones also drift, stick at one value or fail. The noise estimate cannot see a stuck sensor. It would call it perfect.
5. **Averages for each quantity.** The plain rule uses the same number of readings for all three quantities. One number for each, or half the nodes with 2 readings and half with 3, would give the plain rule finer steps. That may remove the coverage advantage of hesitation in the noisiest scenarios.
6. **Early action on noise.** Hesitation fails by reacting late. A rule that sends at once after two crossed readings in a row may keep the even battery use without the delay.
7. **Comparison with TEEN** and other threshold protocols on the same field and seeds.
8. **Late reports.** We count an event as caught within one hour. We do not know how late the others arrive, or whether the same nodes always miss them.
9. **Field size and density.** We tested 100 m and 200 m at one density. Cluster heads did not pay off at 100 m in our earlier runs.
10. **What a missed event costs.** The 95% limit is our choice. A crop expert should say whether missing 1 heat event in 20 is acceptable.
11. **Literature check.** Send-once rules with a flag for each quantity may already exist. We have not searched for this. It decides whether the fix can be presented as new.

## 11. Limits of this study

- All data is simulated.
- The seeds 3001 to 3040 are new for the tuned settings. The sweeps over timers, loss, idle cost, head share, κ and M also ran on them. No best value from such a sweep should be quoted as a tested result. Only the two settings checked on seeds 4001 to 4040 are free of this problem.
- The four scenarios and the 95% limit are our choices.
- Settings were tuned on the regions router and then used on all routers.
- Tests A, B and C use a straight line between plain settings. The true curve between two points is unknown.
- `alarm_precision` and the split of missed events come from new code in the scratch copy. They were checked on one case made by hand and by comparing totals, not by a second implementation.

## 12. Conclusion

The research set out to show that hesitation saves battery in a farm sensor network. Inside our model its steady effect is to even out battery use between good and bad sensors. The larger result came from checking our own rule. One shared flag caused most of the missed events. Giving each quantity its own flag allows a tuned rule that covers the field 4.3 to 6.4 times as long as the 2016 protocol. With that fix in place, a noise-aware setting with a stricter target covers 16% to 20% more in the two noisiest scenarios.

Most fixes are small. We recommend this order:

1. Put the three flags into `wsnsim/sending.py` with a test for overlapping events, and correct the design document.
2. Tune on all four scenarios together and compare rules at equal caught share.
3. Make DEEC the default router and present the sending rule as the contribution.
4. Rename the rule.
5. Add packet loss with acknowledgements and a sleep cost, then tune again.
6. Look for measured farm weather.

In our judgement, steps 1 to 4 and the literature check of section 10 are enough for a conference paper about the simulation. Steps 5 and 6 are needed for a claim about real farms.

## Appendix A. All metrics

Regions router, 40 new seeds. Errors are the means in °C, % and %.

**Scenario good**

| Protocol | covered_rounds | first_dead | half_dead | caught_share | Error, temperature | Error, moisture | Error, humidity | send_rate | alarm_precision | Holds limits |
|---|---|---|---|---|---|---|---|---|---|---|
| Paper, own_trigger | 1920 ± 375 | 1030 ± 269 | 2832 ± 291 | 0.9515 ± 0.0194 | 3.06 | 6.76 | 7.00 | 0.479 | 0.705 | no: temperature, moisture, humidity |
| Paper, always | 1885 ± 354 | 1025 ± 255 | 2792 ± 276 | 0.9978 ± 0.0013 | 0.68 | 1.44 | 1.91 | 0.479 | 0.872 | yes |
| Paper limits, sent once, one flag | 4189 ± 193 | 2548 ± 243 | 5844 ± 99 | 0.9384 ± 0.0154 | 0.75 | 1.47 | 2.13 | 0.231 | 0.948 | no: caught share |
| Paper limits, sent once, three flags | 4013 ± 215 | 2418 ± 226 | 5690 ± 203 | 0.9924 ± 0.0022 | 0.74 | 1.46 | 2.12 | 0.239 | 0.950 | yes |
| Plain, one flag | 3749 ± 158 | 2270 ± 224 | 5198 ± 95 | 0.9502 ± 0.0102 | 0.63 | 1.60 | 1.62 | 0.260 | 0.949 | yes |
| Hesitant, one flag | 3749 ± 158 | 2270 ± 224 | 5198 ± 95 | 0.9502 ± 0.0102 | 0.63 | 1.60 | 1.62 | 0.260 | 0.949 | yes |
| Plain, three flags | 12283 ± 1292 | 7462 ± 1089 | 17246 ± 917 | 0.9758 ± 0.0066 | 1.98 | 1.92 | 4.78 | 0.068 | 0.964 | yes |
| Hesitant, three flags | 11865 ± 1225 | 7260 ± 1046 | 16677 ± 836 | 0.9758 ± 0.0065 | 1.88 | 1.86 | 4.62 | 0.070 | 0.964 | yes |

**Scenario some_noisy**

| Protocol | covered_rounds | first_dead | half_dead | caught_share | Error, temperature | Error, moisture | Error, humidity | send_rate | alarm_precision | Holds limits |
|---|---|---|---|---|---|---|---|---|---|---|
| Paper, own_trigger | 1856 ± 337 | 990 ± 238 | 2693 ± 257 | 0.9492 ± 0.0190 | 2.87 | 5.64 | 6.73 | 0.499 | 0.738 | no: caught share, temperature, moisture, humidity |
| Paper, always | 1829 ± 314 | 984 ± 229 | 2655 ± 246 | 0.9965 ± 0.0013 | 0.94 | 2.53 | 2.74 | 0.499 | 0.838 | yes |
| Paper limits, sent once, one flag | 3638 ± 191 | 1760 ± 247 | 4498 ± 89 | 0.9408 ± 0.0140 | 0.96 | 2.43 | 2.80 | 0.267 | 0.921 | no: caught share |
| Paper limits, sent once, three flags | 3450 ± 212 | 1650 ± 264 | 4345 ± 121 | 0.9912 ± 0.0023 | 0.95 | 2.41 | 2.78 | 0.278 | 0.924 | yes |
| Plain, one flag | 2712 ± 190 | 828 ± 114 | 3418 ± 69 | 0.9577 ± 0.0092 | 0.81 | 2.26 | 2.26 | 0.355 | 0.929 | yes |
| Hesitant, one flag | 2713 ± 191 | 829 ± 113 | 3418 ± 68 | 0.9577 ± 0.0092 | 0.81 | 2.26 | 2.26 | 0.355 | 0.929 | yes |
| Plain, three flags | 9864 ± 1015 | 4464 ± 1086 | 12523 ± 677 | 0.9719 ± 0.0070 | 1.91 | 2.23 | 4.69 | 0.083 | 0.947 | yes |
| Hesitant, three flags | 10779 ± 1074 | 6277 ± 1009 | 14587 ± 916 | 0.9584 ± 0.0075 | 1.89 | 2.14 | 4.68 | 0.077 | 0.951 | yes |

**Scenario many_noisy**

| Protocol | covered_rounds | first_dead | half_dead | caught_share | Error, temperature | Error, moisture | Error, humidity | send_rate | alarm_precision | Holds limits |
|---|---|---|---|---|---|---|---|---|---|---|
| Paper, own_trigger | 1695 ± 235 | 867 ± 160 | 2293 ± 155 | 0.9481 ± 0.0175 | 2.49 | 5.12 | 6.22 | 0.562 | 0.758 | no: caught share, temperature, moisture, humidity |
| Paper, always | 1679 ± 228 | 870 ± 162 | 2271 ± 152 | 0.9936 ± 0.0015 | 1.33 | 3.82 | 3.92 | 0.562 | 0.809 | yes |
| Paper limits, sent once, one flag | 2726 ± 153 | 1156 ± 152 | 3163 ± 57 | 0.9502 ± 0.0119 | 1.27 | 3.57 | 3.78 | 0.347 | 0.885 | yes |
| Paper limits, sent once, three flags | 2621 ± 172 | 1111 ± 156 | 3048 ± 92 | 0.9897 ± 0.0025 | 1.27 | 3.56 | 3.77 | 0.359 | 0.887 | yes |
| Plain, one flag | 1951 ± 131 | 697 ± 82 | 2293 ± 51 | 0.9633 ± 0.0080 | 1.15 | 3.36 | 3.36 | 0.461 | 0.895 | yes |
| Hesitant, one flag | 2091 ± 125 | 777 ± 94 | 2450 ± 52 | 0.9620 ± 0.0087 | 1.17 | 3.43 | 2.67 | 0.440 | 0.893 | yes |
| Plain, three flags | 7278 ± 733 | 3103 ± 649 | 8751 ± 530 | 0.9667 ± 0.0079 | 1.86 | 2.79 | 4.70 | 0.109 | 0.924 | yes |
| Hesitant, three flags | 9660 ± 886 | 5347 ± 929 | 13019 ± 963 | 0.9325 ± 0.0099 | 1.88 | 2.51 | 4.72 | 0.086 | 0.934 | no: caught share |

**Scenario few_very_noisy**

| Protocol | covered_rounds | first_dead | half_dead | caught_share | Error, temperature | Error, moisture | Error, humidity | send_rate | alarm_precision | Holds limits |
|---|---|---|---|---|---|---|---|---|---|---|
| Paper, own_trigger | 1685 ± 249 | 763 ± 116 | 2308 ± 172 | 0.9470 ± 0.0193 | 2.80 | 6.09 | 6.92 | 0.562 | 0.739 | no: caught share, temperature, moisture, humidity |
| Paper, always | 1673 ± 241 | 765 ± 112 | 2248 ± 158 | 0.9944 ± 0.0016 | 1.44 | 4.13 | 4.27 | 0.562 | 0.821 | yes |
| Paper limits, sent once, one flag | 2959 ± 223 | 841 ± 110 | 3690 ± 78 | 0.9466 ± 0.0131 | 1.31 | 3.61 | 3.87 | 0.324 | 0.899 | no: caught share |
| Paper limits, sent once, three flags | 2870 ± 213 | 826 ± 109 | 3579 ± 90 | 0.9903 ± 0.0023 | 1.31 | 3.62 | 3.88 | 0.333 | 0.900 | yes |
| Plain, one flag | 2616 ± 185 | 684 ± 80 | 3227 ± 72 | 0.9567 ± 0.0092 | 1.23 | 3.56 | 3.57 | 0.371 | 0.903 | yes |
| Hesitant, one flag | 2680 ± 188 | 788 ± 96 | 3370 ± 68 | 0.9523 ± 0.0093 | 0.99 | 3.70 | 2.83 | 0.359 | 0.906 | yes |
| Plain, three flags | 7711 ± 686 | 1922 ± 333 | 9398 ± 439 | 0.9699 ± 0.0077 | 1.98 | 2.75 | 4.95 | 0.103 | 0.937 | yes |
| Hesitant, three flags | 9819 ± 961 | 5000 ± 1069 | 12508 ± 673 | 0.9363 ± 0.0085 | 1.90 | 2.53 | 4.76 | 0.083 | 0.939 | no: caught share |

## Appendix B. Runs and reproduction

**Checks on the repository code, unchanged**

| Command | Result |
|---|---|
| `pytest -q` | 197 passed in 311 s |
| `ruff check wsnsim tests` | no findings |
| `python -m wsnsim.cli baseline` | passes, same numbers as docs/reports/baseline.md |
| `python -m wsnsim.cli compare` | same file as docs/reports/hesitation_check.md, byte for byte |

**New runs in the scratch copy**

| Experiment | Section | Seeds | Runs |
|---|---|---|---|
| All sending rules | 7.2 to 7.4 | 40 | 1280 |
| Timer controls | 7.3, 7.4 | 20 | 1120 |
| Test A | 7.5 | 20 | 1600 |
| Tests B and C | 7.5 | 40 | 2080 |
| Routers and head share | 7.6 | 20 | 1720 |
| Packet loss | 7.7 | 20 | 700 |
| Sleep cost | 7.8 | 20 | 720 |
| Noise and sensing range | 7.9 | 20 | 1120 |
| Ten weathers | 7.10 | 20 | 2800 |
| Winners of the other searches | 7.11 | 40 | 1600 |
| Final check on unused seeds | 7.5 | 40 | 480 |
| **Total for evaluation** | | | **15220** |
| Tuning with Optuna and searches for tests B and C | | 12 | 64800 |
| Two runs of the genetic algorithm | | 12 | 74880 |
| Weather search | | 20 | 20000 |

We stopped one search halfway: tuning with one flag and a temperature limit below 1.5 °C. We also dropped a third Optuna seed for each flag version. This freed the computer for the comparison at equal caught share.

**Exact settings**

The plain rule is our recommendation, because it is simpler and passes in more weathers. The hesitant setting is the one tuned to a caught share of 0.97. Both are only valid with three flags. With the current code they would miss many events, so do not paste them into config.yaml before the fix.

```yaml
plain:
  mild_limits: [4.204204510302805, 13.93168505388855, 11.69744661920097]
  timer_rounds: 94
  window: 2
hesitant:
  mild_limits: [4.022492863636442, 17.2699089082609, 11.685129337694182]
  timer_rounds: 80
  noise_factor: 0.8955712079525289
  max_window: 6
```

**Files**

The code and data of the new experiments are in `results/final_report/`. Git ignores that folder, so make your own backup. It holds the scratch copy in `simulator`, one CSV for each experiment in `data`, the experiment definitions in `specs`, the logs, and the scripts that made the tables in `paper_scripts`.

| Section | Definition in `specs` |
|---|---|
| 7.2 to 7.4 | ablation, timer, timer_long |
| 7.5 | curve for test A, front_eval for test B, front_noisy for test C, confirm for the final check |
| 7.6 | routers, shares |
| 7.7 to 7.9 | loss, loss_hes97, idle, noise, sensing |
| 7.10 | weathers, weathers_hes97 |
| 7.11 | winners, winners_ga_pq |

To run an experiment again in PowerShell, start in `results/final_report/`:

```
Move-Item data simulator\out
cd simulator
..\..\..\.venv\Scripts\python.exe lab.py --processes 12 grid ..\specs\ablation.json new_ablation.csv
..\..\..\.venv\Scripts\python.exe lab.py table new_ablation.csv --by noise,protocol --metrics covered_rounds,caught_share
```

We tested this layout on an identical copy. Eight reruns gave exactly the stored rows.

## References

1. S. Maurya, V. K. Jain. Computers and Electronics in Agriculture 130, 20-37, 2016. https://doi.org/10.1016/j.compag.2016.09.016
2. W. B. Heinzelman, A. P. Chandrakasan, H. Balakrishnan. IEEE Transactions on Wireless Communications 1(4), 660-670, 2002. https://doi.org/10.1109/twc.2002.804190
3. L. Qing, Q. Zhu, M. Wang. Computer Communications 29(12), 2230-2237, 2006. https://doi.org/10.1016/j.comcom.2006.02.017
4. A. Manjeshwar, D. P. Agrawal. TEEN. IPDPS 2001, 2009-2015. https://doi.org/10.1109/IPDPS.2001.925197
5. M. Miskowicz. Send-on-delta. Sensors 6(1), 49-63, 2006. https://doi.org/10.3390/s6010049
6. K. T. Atanassov. Intuitionistic fuzzy sets. Fuzzy Sets and Systems 20(1), 87-96, 1986. https://doi.org/10.1016/S0165-0114(86)80034-3
7. V. Torra. Hesitant fuzzy sets. International Journal of Intelligent Systems 25, 529-539, 2010. https://doi.org/10.1002/int.20418
8. H. M. Jawad et al. Energy-efficient wireless sensor networks for precision agriculture: a review. Sensors 17(8), 1781, 2017. https://doi.org/10.3390/s17081781
9. D. Kotz et al. Experimental evaluation of wireless simulation assumptions. MSWiM 2004, 78-82. https://doi.org/10.1145/1023663.1023679
10. T. Akiba et al. Optuna. KDD 2019, 2623-2631. https://doi.org/10.1145/3292500.3330701
11. F.-A. Fortin et al. DEAP. Journal of Machine Learning Research 13, 2171-2175, 2012.
12. S. K. Lam, A. Pitrou, S. Seibert. Numba. LLVM-HPC 2015. https://doi.org/10.1145/2833157.2833162
