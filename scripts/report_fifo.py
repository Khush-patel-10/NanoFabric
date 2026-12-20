"""Summarize independent builds without merging parameter-specific counters."""
import csv
import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

report = Path("reports/nf_fifo")
rows = []
totals = Counter()
for width in (1, 4, 8):
    for depth in (1, 2, 4, 8):
        name = f"w{width}d{depth}"
        build = Path("build") / name
        cases = ET.parse(build / "results.xml").findall(".//testcase")
        if len(cases) != 1 or len(cases[0]):
            raise SystemExit(f"{name} failed or skipped")
        stats = json.loads((build / "functional.json").read_text())
        if stats["missing"] or stats["cycles"] < 150000:
            raise SystemExit(f"{name} incomplete")
        (report / "coverage" / f"{name}.json").write_text(json.dumps(stats, indent=2) + "\n")
        row = {"config": name, "status": "PASS"}
        for key in ("cycles", "sent", "received", "flushed", "bins"):
            row[key] = stats[key]
            totals[key] += stats[key]
        counts, hits = Counter(), Counter()
        misses = []
        for line in (build / "coverage.dat").read_text().splitlines():
            if not line.startswith("C '"):
                continue
            meta, value = line[3:].rsplit("' ", 1)
            fields = dict(pair.split("\x02", 1) for pair in meta.split("\x01") if pair)
            if not fields["f"].endswith("/nf_fifo.sv"):
                continue
            kind = fields["page"].split("/")[0]
            counts[kind] += 1
            if int(value):
                hits[kind] += 1
            else:
                misses.append(fields["o"])
                if not (depth == 1 and kind == "v_toggle" and fields["o"] in
                        ("rd_ptr[0]", "wr_ptr[0]")):
                    raise SystemExit(f"{name}: uncovered {fields}")
        for kind in ("v_line", "v_branch", "v_toggle"):
            if not counts[kind]:
                raise SystemExit(f"{name}: missing {kind} data")
            row[kind] = f"{hits[kind]}/{counts[kind]}"
            totals[kind] += counts[kind]
            totals[kind + "_hit"] += hits[kind]
        row["unhit"] = " ".join(misses)
        rows.append(row)

with (report / "regression/matrix.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print(dict(totals))
