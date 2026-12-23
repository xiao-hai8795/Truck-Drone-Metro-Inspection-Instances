# Benchmark Instances for Truck–Drone Cooperative Metro Tunnel Inspection

This repository provides benchmark instances for the truck–drone arc routing problem for metro inspection (TD-ARP-MI).

Each truck–drone team operates jointly to inspect tunnel segments along metro lines. A drone may be launched and recovered at different portals, allowing the truck to travel between them during inspection. The objective is to minimize the total cost of team deployment, truck travel and drone energy consumption while ensuring that each required tunnel segment is inspected exactly once.

The dataset contains 24 full-network instances and 15 subnetworks. Each instance includes the underground network, directed road distances, depot, fleet limit and operating parameters.

## Benchmark Instances

The [instance index](metadata/instance_summary.csv) summarizes the characteristics of all 39 instances.

| Paper reference | Instances | Description |
|---|---|---|
| Table 4 | [15 subnetworks](instances/subnetworks) | 4–18 required edges |
| Tables 5–6 and Figure 8 | [24 full networks](instances/full_networks) | 19–175 required edges |
| Figure 7 | FN03, FN11, FN22 | Changzhou, São Paulo and Changchun |
| Figures 9–10 | [17 operating scenarios](metadata/sensitivity_scenarios.csv) | Six full-network instances |
| Figure 11 | [FN12](instances/full_networks/FN12_Wuxi.json) | Wuxi case study |

The full-network instances comprise 5 small, 13 medium and 6 large networks. Their identifiers, FN01–FN24, follow the order in Table 5.

Subnetwork identifiers indicate the sequence number in Table 4 and the number of required edges. For example, SN05-06 denotes the fifth subnetwork, which contains six required edges. The corresponding parent networks are listed in the instance index.

## Sensitivity Analysis

The sensitivity analysis covers six networks (FN02, FN03, FN14, FN15, FN20 and FN21) and 17 operating scenarios.

Usable battery capacities of 70%, 80% and 90% of nominal capacity are combined with operating time limits of 120, 135, 150, 165 and 180 min. Two additional battery levels, 75% and 85%, are considered at 150 min.

The baseline scenario, `B90_T150`, specifies 473.76 Wh of usable energy per sortie and an operating time limit of 150 min.

All scenario definitions are provided in [sensitivity_scenarios.csv](metadata/sensitivity_scenarios.csv).

## Getting Started

The Python reader requires Python 3.9 or later and uses only the standard library.

Run the following commands from the repository root.

~~~sh
# Load the synthetic example
python examples/read_instance.py

# Load a subnetwork
python examples/read_instance.py instances/subnetworks/SN05-06.json

# Apply a sensitivity scenario
python examples/read_instance.py instances/full_networks/FN02_Nantong.json --scenario B70_T180

# Validate the dataset
python examples/read_instance.py --verify
~~~

The following example illustrates how to access the network data in Python.

~~~python
from examples.read_instance import read_instance, model_input

data = read_instance("instances/full_networks/FN02_Nantong.json")
problem = model_input(data)

truck_km = data["ground_km"][1][2]
tasks = problem["required"]
arcs = problem["underground"]
~~~

See the [data format guide](DATA_FORMAT.md) for field definitions, units, scheduling constraints and a worked example.

## Data Sources and Attribution

The metro networks are based on [OpenStreetMap](https://www.openstreetmap.org/) and other third-party sources. Tunnel segment lengths are estimated from the planar distances between adjacent stations. The instance files omit station names and geographic coordinates. Each depot inherits the road distances to and from its designated anchor station.

OpenStreetMap data © OpenStreetMap contributors, licensed under the [Open Database License (ODbL)](https://www.openstreetmap.org/copyright).

The study reports using [openrouteservice](https://openrouteservice.org/) for road distances. The archived matrices do not identify the routing provider for every city. For openrouteservice results, see the [service terms](https://account.heigit.org/info/tos).
