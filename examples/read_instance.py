"""TD-ARP-MI v2.0. Python 3.9+, standard library only."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARAMS = set("tlimit emax v_truck v_fly v_ins t_launch t_in t_out t_recovery e_in e_out r_fly r_ins r_hover c_pair c_dist c_energy".split())


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rows(name):
    with (ROOT / "metadata" / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def size_group(tasks):
    return "small" if tasks < 60 else "medium" if tasks <= 120 else "large"


def scenarios():
    """Validate the complete design, including the unique reference setting."""
    ids = {"FN02", "FN03", "FN14", "FN15", "FN20", "FN21"}
    expected = {(b, t) for b in (70, 80, 90) for t in range(120, 181, 15)}
    expected.update({(75, 150), (85, 150)})
    records = rows("sensitivity_scenarios.csv")
    check(len(records) == len(expected), "Expected 17 scenarios")
    for row in records:
        b, t = int(row["usable_pct"]), int(row["tlimit_min"])
        check((b, t) in expected, "Unexpected or duplicate setting")
        expected.remove((b, t))
        check(row["scenario_id"] == f"B{b}_T{t}", "Scenario ID")
        selected = row["instance_ids"].split("|")
        check(len(selected) == 6 and set(selected) == ids, "Scenario networks")
        check(float(row["emax_wh"]) == round(526.4*b/100, 2), "Energy limit")
        check(row["baseline"] == str(int((b, t) == (90, 150))), "Baseline")
    return records


def check_chains(nodes, edges):
    """A line is one simple chain. Transfers never create underground links."""
    lines = defaultdict(set)
    adj = defaultdict(set)
    for v in nodes[1:]:
        for key in ("line", "site"):
            check(type(v[key]) is int and v[key] > 0, "Portal label")
        lines[v["line"]].add(v["id"])
    for e in edges:
        u, v = e["u"], e["v"]
        adj[u].add(v)
        adj[v].add(u)
    for line, members in lines.items():
        degrees = [len(adj[i]) for i in members]
        check(degrees.count(1) == 2 and set(degrees) <= {1, 2}, f"Invalid chain {line}")
        todo, visited = [min(members)], set()
        while todo:
            i = todo.pop()
            if i not in visited:
                visited.add(i)
                todo.extend(adj[i] - visited)
        check(visited == members, f"Disconnected line {line}")


def read_instance(path, scenario=None):
    """Read one self-contained JSON. A scenario ID optionally overrides two values."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    check(data["schema_version"] == "2.0", "Unsupported schema")
    nodes = data["nodes"]
    n = len(nodes)
    check([v["id"] for v in nodes] == list(range(n)) and data["depot"] == 0, "Node order")
    check(type(data["max_teams"]) is int and data["max_teams"] > 0, "Fleet")
    kind, key = data["instance_type"], data["instance_id"]
    check(n > 2 and data["num_portals"] == n-1, "Portal count")
    check(nodes[0]["site"] is None and nodes[0]["line"] is None, "Depot")
    count = len(data["edges"])
    check(data["num_required_edges"] == count, "Task count")
    if kind == "subnet":
        check(re.fullmatch(r"SN[0-9]{2}-[0-9]{2}", key) and int(key[-2:]) == count, key)
        check(re.fullmatch(r"FN[0-9]{2}", data["parent_id"] or ""), "Parent ID")
        ix = [v["parent_node"] for v in nodes]
        check(all(type(i) is int and i >= 0 for i in ix) and ix[0] == 0 and len(set(ix)) == n, key)
        check(data["max_teams"] == 2, "Subnet team limit")
    else:
        check(kind in ("full", "synthetic") and data["parent_id"] is None, "Instance type")
        if kind == "full":
            check(re.fullmatch(r"FN[0-9]{2}", key), key)
            check(data["max_teams"] == {"small": 5, "medium": 17, "large": 20}[size_group(count)], "Fleet limit")
    g = data["ground_km"]
    check(len(g) == n and all(len(r) == n for r in g), "Matrix shape")
    check(all(math.isfinite(d) and d >= 0 for r in g for d in r), "Road length")
    check(all(g[i][i] == 0 for i in range(n)), "Matrix diagonal")
    for i in range(1, n):
        for j in range(1, i):
            same = nodes[i]["site"] == nodes[j]["site"]
            check((g[i][j] == 0) == same == (g[j][i] == 0), "Site mismatch")
    seen = set()
    for k, edge in enumerate(data["edges"], 1):
        u, v, km = edge["u"], edge["v"], edge["km"]
        check(edge["id"] == k and edge["required"] is True, "Task ID or flag")
        check(0 < u < n and 0 < v < n and u != v, "Edge endpoints")
        check(nodes[u]["line"] == nodes[v]["line"], "Cross-line tunnel")
        pair = tuple(sorted((u, v)))
        check(pair not in seen and math.isfinite(km) and km > 0, "Invalid edge")
        seen.add(pair)
    check_chains(nodes, data["edges"])
    p = data["parameters"]
    check(set(p) == PARAMS and all(math.isfinite(x) and x > 0 for x in p.values()), "Parameters")
    if scenario is not None:
        matches = [r for r in scenarios() if r["scenario_id"] == scenario]
        check(len(matches) == 1, "Unknown scenario")
        r = matches[0]
        check(data["instance_id"] in r["instance_ids"].split("|"), "Scenario not applicable")
        p.update(emax=float(r["emax_wh"]), tlimit=int(r["tlimit_min"]))
    return data


def model_input(data):
    """Expand bidirectional tunnels, keeping the service list undirected."""
    e = data["edges"]
    return dict(depot=data["depot"], teams=data["max_teams"],
                ground=[(i, j, km) for i, row in enumerate(data["ground_km"])
                        for j, km in enumerate(row)],
                underground=[(x[a], x[b], x["km"]) for x in e
                             for a, b in [("u", "v"), ("v", "u")]],
                required=[(x["u"], x["v"]) for x in e if x["required"]],
                parameters=data["parameters"].copy())


def verify():
    listed = set()
    for line in (ROOT / "metadata/checksums.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        check(name not in listed and (ROOT / name).resolve().is_relative_to(ROOT), name)
        listed.add(name)
        check(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name)
    summary = rows("instance_summary.csv")
    paths = {r["instance_id"]: ROOT / r["file"] for r in summary}
    check(len(paths) == len(summary) == 39 and set(paths.values()) == set((ROOT / "instances").rglob("*.json")), "Inventory")
    required = {"metadata/instance_summary.csv", "metadata/sensitivity_scenarios.csv",
                "examples/read_instance.py", "examples/demo.json"}
    check(required.union(r["file"] for r in summary) <= listed, "Incomplete manifest")
    cases = {}
    for r in summary:
        k = r["instance_id"]
        d = cases[k] = read_instance(paths[k])
        check(k == d["instance_id"] and r["instance_type"] == d["instance_type"] and r["parent_id"] == (d["parent_id"] or ""), k)
        group = size_group(len(d["edges"])) if d["instance_type"] == "full" else ""
        check(group == r["size_group"], "Scale group: " + k)
        check(d["parameters"]["emax"] == 473.76 and d["parameters"]["tlimit"] == 150, k)
        check([int(r[c]) for c in ("portals", "lines", "required_edges", "max_teams")] ==
              [len(d["nodes"])-1, len({x["line"] for x in d["nodes"][1:]}), len(d["edges"]), d["max_teams"]], k)
    check(sum(d["instance_type"] == "full" for d in cases.values()) == 24, "Full count")
    for k, d in cases.items():
        if d["instance_type"] != "subnet":
            continue
        parent = cases[d["parent_id"]]
        ix = [x["parent_node"] for x in d["nodes"]]
        check(ix[0] == 0 and len(set(ix)) == len(ix), k)
        check(parent["instance_type"] == "full" and max(ix) < len(parent["nodes"]), k)
        check(d["parameters"] == parent["parameters"], k)
        for attr in ("line", "site"):
            for i, u in enumerate(ix):
                for j, v in enumerate(ix[:i]):
                    local = d["nodes"][i][attr] == d["nodes"][j][attr]
                    inherited = parent["nodes"][u][attr] == parent["nodes"][v][attr]
                    check(local == inherited, k + " parent " + attr)
        check(d["ground_km"] == [[parent["ground_km"][i][j] for j in ix] for i in ix], k)
        edges = {(x["u"], x["v"], x["km"]) for x in parent["edges"]}
        check(all((ix[x["u"]], ix[x["v"]], x["km"]) in edges for x in d["edges"]), k)
    check(all(d["parameters"] == cases["FN01"]["parameters"] for d in cases.values()), "Baseline parameters")
    pairs = set()
    for r in rows("sensitivity_scenarios.csv"):
        for k in r["instance_ids"].split("|"):
            p = read_instance(paths[k], r["scenario_id"])["parameters"]
            check(math.isclose(p["emax"], 526.4 * int(r["usable_pct"]) / 100), k)
            pairs.add((k, p["tlimit"], p["emax"]))
    check(len(pairs) == 102, "Scenario count")
    print("Verified checksums, 24 full networks, 15 subnets and 102 scenario applications.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--scenario")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify()
    else:
        d = read_instance(args.file or ROOT / "examples/demo.json", args.scenario)
        m = model_input(d)
        print(d["instance_id"], "teams:", m["teams"], "tasks:", len(m["required"]),
              "tunnel arcs:", len(m["underground"]), "Wh:", m["parameters"]["emax"],
              "min:", m["parameters"]["tlimit"])
