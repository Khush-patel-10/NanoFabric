"""Validate per-width reports. Zero emitted counters are N/A, never a pass percentage."""
import csv
import json
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

report = Path("reports/nf_crossbar")
rows, functional, synthesis = [], {}, []
for width in (1, 4, 8):
    build = Path("build/crossbar") / f"w{width}"
    cases = ET.parse(build / "results.xml").findall(".//testcase")
    if len(cases) != 1 or len(cases[0]):
        raise SystemExit(f"Failed or skipped width {width}, see {build}/run.log")
    stats = json.loads((build / "functional.json").read_text())
    row = dict(width=width, status="PASS", vectors=stats["vectors"],
               exhaustive=stats["exhaustive"], random=sum(n for _, n in stats["seed_vectors"]))
    for key, configs in (("legal", 7), ("duplicate", 2), ("multi_hot", 7)):
        row[key] = sum(stats["selection_counts"][key].values())
        if row[key] != configs * (1 << (2 * width)):
            raise SystemExit(f"Incomplete {key} sweep at width {width}")
    if sum(row[k] for k in ("legal", "duplicate", "multi_hot")) != row["exhaustive"]:
        raise SystemExit(f"Domain accounting mismatch at width {width}")
    if row["vectors"] != row["exhaustive"] + row["random"] + 512 + 128 * width:
        raise SystemExit(f"Unexpected number of vectors at width {width}")
    row["transitions"] = len(stats["transitions"])
    row["source_dest_data"] = sum(stats["source_dest_data"].values())
    if row["transitions"] != 256 or row["source_dest_data"] != 4*(1 << width):
        raise SystemExit(f"Missing functional bins at width {width}")

    hits, totals = Counter(), Counter()
    for line in (build / "coverage.dat").read_text().splitlines():
        if not line.startswith("C '"):
            continue
        meta, count = line[3:].rsplit("' ", 1)
        fields = dict(p.split("\x02", 1) for p in meta.split("\x01") if p)
        if not fields["f"].endswith("/nf_crossbar.sv"):
            continue
        kind = fields["page"].split("/")[0]
        totals[kind] += 1
        hits[kind] += int(count) > 0
        if int(count) == 0:
            raise SystemExit(f"Review unhit width {width} counter {fields}")
    if totals["v_toggle"] < 4*width + 4:
        raise SystemExit("Missing port toggle counters")
    for kind in ("v_line", "v_branch", "v_toggle"):
        row[kind] = f"{hits[kind]}/{totals[kind]}" if totals[kind] else "N/A"
    # Count reachable functional bins separately from exhaustive vector counts.
    # Legal encodings, route × activity, source × destination and source × destination × data.
    stats["functional_bins"] = {
        "legal": 7 + len(stats["activity"]) + len(stats["source_dest_data"]) + row["source_dest_data"],
        "duplicate": 2 + sum(stats["duplicate_data"].values()),
        "multi_hot": 7 + len(stats["multi_hot_patterns"]),
        "ordered_transitions": row["transitions"],
    }
    target = {"legal": 18 + 4*(1 << width), "duplicate": 2 + 2*(1 << width),
              "multi_hot": 13 if width == 1 else 16, "ordered_transitions": 256}
    if stats["functional_bins"] != target:
        raise SystemExit(f"Unexpected functional bin count at width {width}")
    stats["code"] = {key: row[key] for key in ("v_line", "v_branch", "v_toggle")}
    functional[width] = stats
    rows.append(row)
    synthesis.append((build/"cone.txt").read_text() + (build/"stat.txt").read_text())

(report/"synthesis.txt").write_text("\n".join(synthesis))
(report/"coverage.json").write_text(json.dumps(functional, indent=2) + "\n")
with (report/"regression.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print((report/"regression.csv").read_text())
