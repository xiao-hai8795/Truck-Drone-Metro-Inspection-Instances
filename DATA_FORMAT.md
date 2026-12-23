# TD-ARP-MI data format

## 1. File structure

Each UTF-8 JSON file contains one complete baseline instance in schema version 2.0. Use double precision for distances and costs. Round only the reported results. The inventory is [instance_summary.csv](metadata/instance_summary.csv).

## 2. Instance fields

| Field | Type | Meaning |
|---|---|---|
| schema_version | string | File format version, independent of the dataset revision |
| instance_id | string | Stable identifier within the collection |
| instance_type | string | `full`, `subnet` or `synthetic` for the example |
| parent_id | string or null | Full network ID for a subnet, otherwise null |
| num_portals | integer | Number of logical portals, excluding the depot |
| num_required_edges | integer | Number of physical inspection tasks, each counted once |
| max_teams | integer | Available truck–drone pairs, not the number dispatched |
| depot | integer | Index 0 |
| parameters | object | Baseline operating limits and costs in Section 4 |
| nodes | array | Depot followed by logical portals in ID order |
| edges | array | One record for each physical tunnel segment |
| ground_km | matrix | Directed road distances including the depot |

Full networks are classified by the number of required edges. Subnetworks have no assigned size group. Their range below describes the 15 supplied instances.

| Network type | Size group | Required edges | Maximum teams |
|---|---|---:|---:|
| Full network | Small | < 60 | 5 |
| Full network | Medium | 60–120 | 17 |
| Full network | Large | > 120 | 20 |
| Subnetwork | Blank | 4–18 | 2 |

Inventory columns `portals`, `lines` and `required_edges` exclude the depot, count distinct underground lines and count tasks, respectively. Paths are relative to the repository root.

## 3. Network representation

- **Nodes.** IDs run from 0 through `num_portals`. The depot has null `line` and `site`. A portal belongs to one underground line. Portals with equal site IDs represent the same ground location under the benchmark's same-name convention. This modelling assumption does not guarantee geographic coincidence. These portals remain distinct in the underground network.
- **Subnets.** IDs are local. Each node, including the depot, has a `parent_node` ID in the full network. Map both endpoints to identify the corresponding parent edge. Local line and site numbers may differ from the parent labels.
- **Tunnels.** Each record contains an integer `id` starting at 1, endpoints `u` and `v`, length `km` and a Boolean `required`. In this release every edge requires inspection. Each line is a simple chain. Expand each edge into two travel arcs of equal length. Inspect the physical edge exactly once in either direction. Empty flight does not count as inspection.
- **Roads.** Row i, column j gives the distance from i to j. The matrix has `num_portals + 1` rows and columns. Keep the supplied depot row and column even when a portal is co-located with the depot. Road distances are generally asymmetric. Zero-valued entries represent valid ground transfers. Do not symmetrize, infer distances from coordinates or apply shortest-path closure.

## 4. Baseline parameters

| Key | Value | Unit | Meaning |
|---|---:|---|---|
| tlimit | 150 | min | Deadline per team including return |
| emax | 473.76 | Wh | Usable energy per sortie, including vertical travel |
| v_truck | 0.75 | km/min | Truck speed |
| v_fly | 0.60 | km/min | Empty flight speed |
| v_ins | 0.30 | km/min | Inspection speed |
| t_launch | 3 | min | Launch preparation |
| t_in | 2 | min | Descent |
| t_out | 3 | min | Ascent |
| t_recovery | 5 | min | Recovery and battery replacement combined |
| e_in | 26 | Wh | Descent energy |
| e_out | 42 | Wh | Ascent energy |
| r_fly | 13 | Wh/min | Empty flight |
| r_ins | 16 | Wh/min | Inspection |
| r_hover | 14 | Wh/min | Hovering |
| c_pair | 40 | USD/team | Dispatch charge |
| c_dist | 0.78 | USD/km | Truck travel |
| c_energy | 0.02 | USD/Wh | Drone energy |

## 5. Scheduling and synchronization

A truck and its drone stay paired. Every dispatched team starts and ends at the depot. During one sortie the drone inspects a nonempty continuous segment in one direction on a single line. It may fly empty along simple paths on that line before and after inspection. Changing lines requires recovery and ground transfer, possibly over zero distance.

Divide distance by the appropriate speed. Let $T$ be truck travel time from release to recovery and $D$ the sum of descent, empty flight, inspection and ascent times. Both start after preparation. The drone hovers when the truck arrives late. Otherwise the truck waits.

$$h=\max(0,T-D),\qquad t_{\mathrm{sortie}}=t_{\mathrm{launch}}+\max(T,D)+t_{\mathrm{recovery}}.$$

Add the truck transfers between sorties and both depot legs to the sum of sortie times. Each team must finish within `tlimit`.

## 6. Energy

For each sortie, let $f$ and $s$ denote minutes of empty flight and inspection. The battery is replaced after recovery.

$$E=e_{\mathrm{in}}+e_{\mathrm{out}}+r_{\mathrm{fly}} f+r_{\mathrm{ins}} s+r_{\mathrm{hover}} h \le E_{\max}.$$

The vertical energy terms already cover descent and ascent. Do not deduct them a second time.

## 7. Objective

Let $N_{\mathrm{team}}$ denote the number of deployed teams, $D_{\mathrm{truck}}$ the total truck distance in km and $E_{\mathrm{total}}$ the total drone energy consumption in Wh. The objective is to minimize total cost in USD.

$$C=c_{\mathrm{pair}} N_{\mathrm{team}}+c_{\mathrm{dist}} D_{\mathrm{truck}}+c_{\mathrm{energy}} E_{\mathrm{total}}.$$

Charge each deployed team once, regardless of the number of sorties. Include all truck movements in the distance term, even when the drone is airborne.

## 8. Sensitivity scenarios

In [sensitivity_scenarios.csv](metadata/sensitivity_scenarios.csv), split `instance_ids` at the vertical bar. Each row applies to all six IDs. The ID B70_T180 denotes 70% usable energy and 180 min. Replace only `emax` and `tlimit` with `emax_wh` and `tlimit_min`. The field `usable_pct` is a percentage of 526.4 Wh nominal energy. The unique row with `baseline=1` is B90_T150. Recompute any derived bounds after applying overrides.

## 9. Worked example

The following feasible schedule for the synthetic instance [demo.json](examples/demo.json) provides a numerical check for implementations. It uses one team and covers both required edges exactly once. Optimality is not assumed.

The truck follows 0 → 1 → 2 → 3 → 4 → 0. The drone inspects 1 → 2 on line 1 and 3 → 4 on line 2. Portals 2 and 3 share a site, so changing lines requires no truck travel. The truck reaches both recovery portals before the drone. Neither sortie requires empty flight or hovering.

| Quantity | Sortie 1 | Sortie 2 |
|---|---:|---:|
| Inspection distance (km) | 1.2000 | 1.0000 |
| Inspection time (min) | 4.0000 | 3.3333 |
| Drone time including descent and ascent (min) | 9.0000 | 8.3333 |
| Concurrent truck travel time (min) | 2.0000 | 2.6667 |
| Sortie time including preparation and recovery (min) | 17.0000 | 16.3333 |
| Drone energy (Wh) | 132.0000 | 121.3333 |

Both sorties satisfy the 473.76 Wh limit. The five truck legs span 1.0, 1.5, 0, 2.0 and 4.1 km, for a total of **8.60 km**. The two depot legs add 6.8 min to the combined sortie time. The team returns after **40.1333 min**, within the 150 min limit. Total drone energy consumption is **253.3333 Wh**.

| Cost component | USD |
|---|---:|
| Team deployment | 40.0000 |
| Truck travel | 6.7080 |
| Drone energy | 5.0667 |
| **Total** | **51.7747** |

All totals use unrounded intermediate values. The supplied reader validates inputs only. Use the values above to check a schedule evaluator.

The reader returns the JSON object. Calling `model_input(data)` yields `depot`, `teams`, `parameters`, a list of endpoint pairs in `required`, and directed triples (origin, destination, km) in `underground` and `ground`. Retain the original node records for line and site labels.
