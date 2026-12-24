# Sending rules

Config: `paper` (rigid and mild limits, timer), `sending`. Files: sending.py, hesitation.py.

One function covers the paper's rule and the plain rule. The hesitant rule changes only how many readings are averaged.

## What a node remembers

- The value it last sent, for each of the three quantities.
- The crossed flag of its last packet, false at the start.
- The round of its last packet. It starts at −floor(u · timer) with u uniform between 0 and 1, so timers are staggered.
- Its last 32 readings and its noise estimate, for each quantity.

In round 1, the last sent value and the BS's record are both set to the node's first reading.

## Decision, every round for every living node

1. Store the new reading.
2. Choose the window m for each quantity: 1 for the paper's rule, `window` for the plain rule, see below for the hesitant rule. Never more than the readings taken so far, and never more than 32.
3. v = average of the last m readings.
4. crossed = temperature ≥ 35, or moisture ≤ 30, or humidity ≤ 30, using v.
5. Send when at least one of these holds:
   - Limit: with repeat_while_crossed on, crossed is true. With it off, crossed differs from the flag of the last packet.
   - Change: v differs from the last sent value by the mild limit T2 or more, for any quantity.
   - Timer: the rounds since the last packet are at least `timer_rounds`.
6. A packet carries v for all three quantities and the crossed flag. The node remembers both.

| Rule | repeat_while_crossed | Window | T2 (°C, %, %) | Timer |
|---|---|---|---|---|
| every_round | on | 1 | any | 1 |
| paper | on | 1 | 4, 10, 10 | 5 |
| plain | off | tuned | tuned | tuned |
| hesitant | off | from hesitation | tuned | tuned |

The rigid limits 35, 30 and 30 are never tuned. The crop sets them.

## Noise estimate

- Start with the third reading. q = (z(t) − 2 · z(t−1) + z(t−2))² / 6, separately for each quantity. This cancels the slow daily change and keeps the jitter.
- For the first 200 rounds, s² is the plain average of all q so far. After that, s² moves by 0.005 · (q − s²) each round.

## Hesitation and window

- π = κ · s · √2 / (κ · s · √2 + T2), with κ = `noise_factor`.
- m = 1 + floor(π · M + 0.5), with M = `max_window`.
- With s = 0, π = 0 and m = 1. The hesitant rule then decides exactly like the plain rule with window 1.
- Do not wait until hesitation drops below a limit. In a test that missed 22% to 44% of events on noisy sensors.

## Intuitionistic fuzzy values

These name the three choices for the paper. Export them for one example node. They do not change the decision in step 5.

- g = 1 when the crossed flag changed, otherwise min(1, |v − last sent| / T2).
- Send: μ = (1 − π) · g.
- Stay silent: ν = (1 − π) · (1 − g).
- Wait for more readings: π. The three always add up to 1.

## Knobs

- Plain rule, five knobs: three mild limits, timer, window.
- Hesitant rule, six knobs: three mild limits, timer, κ, M.
- Their ranges are in `tuning.ranges`. The start values in `sending` are first guesses from a rough test.

## What the rough test showed

- Both tuned rules kept the 200 m field covered 6 to 7 times as long as the paper's protocol.
- The two rules were about even with good sensors. With badly degraded sensors, the hesitant rule covered the field 7% to 9% longer but caught 2 to 3 points fewer events.
- Under the hesitant rule, the first node died 5% to 44% later once some sensors were bad.
- The weather was simulated, so these numbers are a guide for debugging, not results for the paper.
