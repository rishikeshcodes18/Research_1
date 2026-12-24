# Network

Config: `paper`, `network`. Files: network.py, energy.py, heads.py.

## Field and regions

- The field is a square with side L. The base station (BS) stands at the centre, (L/2, L/2).
- The field has nine fixed regions. Corners are given as shares of L, lower left to upper right.
- Region numbers in this doc follow the paper, 1 to 9. In code, region index = number minus 1.

| Region | Ring | Lower left | Upper right | Node type | Nodes at 100 m | Passes data to |
|---|---|---|---|---|---|---|
| 1 | outer | 0.2, 0.8 | 1.0, 1.0 | 2 | 10 | region 5 |
| 2 | outer | 0.0, 0.0 | 0.8, 0.2 | 2 | 10 | region 6 |
| 3 | outer | 0.0, 0.2 | 0.2, 1.0 | 2 | 10 | region 7 |
| 4 | outer | 0.8, 0.0 | 1.0, 0.8 | 2 | 10 | region 8 |
| 5 | middle | 0.4, 0.6 | 0.8, 0.8 | 3 | 6 | BS |
| 6 | middle | 0.2, 0.2 | 0.6, 0.4 | 3 | 6 | BS |
| 7 | middle | 0.2, 0.4 | 0.4, 0.8 | 3 | 6 | BS |
| 8 | middle | 0.6, 0.2 | 0.8, 0.6 | 3 | 6 | BS |
| 9 | inner | 0.4, 0.4 | 0.6, 0.6 | 1 | 36 | BS, every node directly |

- Nodes are placed uniformly at random inside their region. Node order: region 1 first, region 9 last.
- `node_multiplier` scales every count. The match field is 100 m with multiplier 1. The main field is 200 m with multiplier 4, so the density stays the same.

## Node types

| Type | Battery | Sensing range (first guess) |
|---|---|---|
| 1 | 0.3 J | 5 m |
| 2 | 0.6 J | 15 m |
| 3 | 0.9 J | 20 m |

Total battery: 56.4 J on the match field, 225.6 J on the main field.

## Energy per packet, in joules

- N = 4000 bits. d0 = sqrt(e_fs / e_amp), about 87.7 m.
- amp(d) = e_fs · N · d² when d ≤ d0, otherwise e_amp · N · d⁴.
- A node sends its own packet: N · e_elec + amp(d).
- A cluster head sends: N · (e_elec + e_da) + amp(d).
- A cluster head receives one packet: N · (e_elec + e_da). The paper's Eq. (1) leaves this out, but its results are impossible without it.
- The BS has no battery limit. Sensing, waiting and computing cost nothing.

Test values: own packet over 30 m = 2.36e-4 J, over 100 m = 7.20e-4 J. Receiving one packet = 2.20e-4 J. Cluster head sending over 30 m = 2.56e-4 J.

## Cluster head choice

- Every round, each of regions 1 to 8 with living nodes gets one cluster head. Region 9 has none.
- Choose for regions 5 to 8 first. Regions 1 to 4 need those heads.
- Distance d for regions 5 to 8: to the BS. For regions 1 to 4: to the chosen head of the region they pass data to. If that region has no living node: to the BS.
- Distance class: Near when d ≤ near_max, Far when d ≥ far_min, otherwise Considerable. The paper gives both limits for 100 m. Multiply them by L / 100.
- Energy class: High when energy ≥ high_min, Low when energy ≤ low_max, otherwise Medium. These limits never scale.

| Priority, 1 is best | High | Medium | Low |
|---|---|---|---|
| Near | 1 | 2 | 6 |
| Considerable | 3 | 4 | 7 |
| Far | 5 | 8 | 9 |

- The lowest priority number wins. Ties go to the nearer node, then to the one with more energy, then to the lower node index.
- The BS knows every node's exact battery level for this choice, as in the paper.

## Membership values

For the paper's figures only. The choice above does not use them.

- near(d) = 1 when d ≤ near_max, 0 when d ≥ far_min, otherwise (far_min − d) / (far_min − near_max). The paper prints this the wrong way round. Its Fig. 5 is right.
- high(e) = 0 when e ≤ low_max, 1 when e ≥ high_min, otherwise (e − low_max) / (high_min − low_max).
