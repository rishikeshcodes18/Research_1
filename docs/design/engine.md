# Engine

Config: `engine`, `routing`. Files: engine.py, routing.py, plugin_template.py.

## One round, in this order

1. Make the readings (field.md) and decide who sends (sending.md).
2. Fill the routes.
3. Every sending node that is not a cluster head sends its packet, to its cluster head or to the BS. A cluster head pays for each packet it receives.
4. Cluster heads that pass data to another cluster head send. Then cluster heads that send to the BS.
5. The BS updates its record from the packets that arrived.
6. Update the metrics (experiments.md).
7. Subtract the round's costs. A node at 0 J or below dies in this round.

Costs are collected during the round and subtracted at the end, so a node that runs out still finishes its last round. Energy spent plus energy left, counting small negative leftovers, must equal the starting total within 1e-9 J.

## Forwarding

- `own_trigger`, only for the paper's baseline: a cluster head sends only when its own sending rule says so. Packets it received in other rounds are lost.
- `always`, for every other protocol: a cluster head sends when its own rule says so or when it received a packet this round.
- A cluster head sends one packet of N bits per round, however many readings it holds. The next cluster head counts it as one packet.
- A cluster head's own reading is included only when its own rule says send.
- A reading reaches the BS only when every hop sent it in the same round.

## Routes

- `next_hop[i]` is the node that gets node i's packet, or −1 for the BS.
- `is_head[i]` is true when node i collects packets.

| Name | Routes |
|---|---|
| regions | Nodes send to their region's cluster head. Outer cluster heads send to the middle one of the region they pass data to. Middle cluster heads and region 9 send to the BS. |
| direct | Every node sends to the BS. No cluster heads. |
| leach, deec | The friend's functions, loaded from `engine.plugin_path` by file path. |

When the middle region has no living node, the outer cluster head sends straight to the BS.

## Router functions

All four have the same arguments, so they can be swapped. Each is a Numba function that takes only arrays and numbers. It fills `next_hop` and `is_head` in place and returns nothing.

Arguments, in order: round_number, x, y, region, node_type, battery, energy, alive, last_head_round, uniform, side, router_settings, next_hop, is_head.

- `uniform` holds one fresh random number between 0 and 1 per node. Routers never draw their own.
- `last_head_round` is −1 for a node that never led. The engine updates it.
- `router_settings` is a list of numbers. For regions: near_max, far_min, low_max and high_min for the outer regions, then the same four for the middle regions, distances already scaled. For leach and deec: the wanted share of cluster heads.
- A dead node gets −1 and false.
- The friend's functions are called `leach_router` and `deec_router`.
- plugin_template.py holds a working router that sends everything straight to the BS. The friend copies it.

## Speed

- Each step above is its own Numba function with `cache=True`.
- `build_round_loop(router)` returns the loop that runs one block of rounds for that router. It is the only Numba function without `cache=True`, because the router changes. It compiles once per process.
- Python calls the loop block by block and passes in the block's weather, noise and random numbers.
- Expect about 0.1 s for a run on the match field and about 1 s on the main field.

## When a run ends

- A normal run ends when every node is dead, or at the field's `max_rounds`. Nodes still alive then get max_rounds as death round, and the run is marked `capped`.
- A tuning run ends at the first block end where less than `covered_share` of the grid is covered. Coverage never grows back, so covered_rounds is already exact.
