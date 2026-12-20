"""Publish credit results only after all parameter builds pass."""
from collections import Counter
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

report = Path("reports/nf_credit_ctrl")
summary, coverage, generic = [], {}, []
for d in (1, 2, 3, 4, 8):
    build = Path("build/credit") / f"d{d}"
    cases = ET.parse(build / "results.xml").findall(".//testcase")
    if len(cases) != 1 or len(cases[0]):
        raise SystemExit(f"DEPTH {d} failed or skipped, see {build}/run.log")
    data = json.loads((build / "functional.json").read_text())
    if data["depth"] != d or sum(n for _, n in data["seed_steps"]) != 150000:
        raise SystemExit(f"Incomplete credit run at depth {d}")
    row = {key: data[key] for key in ("depth", "cycles", "accepted", "credited", "flushed",
                                        "defensive_cycles", "ignored")}
    for domain, expected in (("legal", 4*(d+1)-2), ("defensive", 2)):
        bins = data[domain]
        inputs = sum(k.startswith("inputs/") for k in bins)
        if inputs != expected or min(bins.values()) < 1:
            raise SystemExit(f"Missing {domain} coverage in depth {d}")
        row[domain+"_inputs"] = inputs
        row[domain+"_bins"] = len(bins)
    totals, hits = Counter(), Counter()
    for line in (build / "coverage.dat").read_text().splitlines():
        if not line.startswith("C '"):
            continue
        meta, count = line[3:].rsplit("' ", 1)
        fields = dict(pair.split("\x02", 1) for pair in meta.split("\x01") if pair)
        if not fields["f"].endswith("/nf_credit_ctrl.sv"):
            continue
        kind = fields["page"].split("/")[0]
        totals[kind] += 1
        hits[kind] += int(count) > 0
        if int(count) == 0:
            raise SystemExit(f"Uncovered point at depth {d}: {fields}")
    for kind in ("v_line", "v_branch", "v_toggle"):
        if not totals[kind]:
            raise SystemExit(f"Missing {kind} at depth {d}")
        row[kind] = f"{hits[kind]}/{totals[kind]}"
    data["code"] = {k: row[k] for k in totals}
    coverage[d] = data
    summary.append(dict(status="PASS", **row))
    synth = (build / "synth.log").read_text()
    stats = synth[synth.rindex("=== nf_credit_ctrl ==="):].split("\n\n", 2)
    cone = (build / "cone.txt").read_text()
    generic.append(f"CREDIT_DEPTH={d}\n{cone}{stats[0]}\n{stats[1]}\n")

(report / "synthesis.txt").write_text("\n".join(generic))
(report / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n")
with (report / "regression.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=summary[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)
print((report / "regression.csv").read_text())
