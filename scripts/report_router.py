"""Collect all hierarchy counters including static wrapper pins."""
from collections import Counter
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

top = sys.argv[1]
build = Path("build/router") / top
cases = ET.parse(build / "results.xml").findall(".//testcase")
if len(cases) != 1 or len(cases[0]):
    raise SystemExit(f"{top} failed or skipped")
data = json.loads((build / "functional.json").read_text())
hits, total, missing = Counter(), Counter(), []
for line in (build / "coverage.dat").read_text().splitlines():
    if line.startswith("C '"):
        meta, value = line[3:].rsplit("' ", 1)
        fields = dict(p.split("\x02", 1) for p in meta.split("\x01") if p)
        kind = fields["page"].split("/")[0]
        total[kind] += 1
        hits[kind] += int(value) > 0
        if not int(value):
            missing.append([Path(fields["f"]).name, fields["l"], fields["o"]])
if not all(total[k] for k in ("v_line","v_branch","v_toggle")):
    raise SystemExit("Missing hierarchy counters")
data["code"] = {k: f"{hits[k]}/{total[k]}" for k in total}
data["misses"] = missing
Path(f"reports/router/{top}.json").write_text(json.dumps(data, indent=2)+"\n")
print(top, {k:v for k,v in data.items() if k != "hits"})
