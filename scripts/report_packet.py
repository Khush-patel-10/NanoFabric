"""Validate Cocotb results before publishing packet-controller coverage."""
from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

build = Path("build/packet")
report = Path("reports/nf_packet_ctrl")
cases = ET.parse(build / "results.xml").findall(".//testcase")
if len(cases) != 1 or len(cases[0]):
    raise SystemExit("Packet controller regression failed or skipped")

stats = json.loads((build / "functional.json").read_text())
hits, totals = Counter(), Counter()
for line in (build / "coverage.dat").read_text().splitlines():
    if line.startswith("C '"):
        meta, value = line[3:].rsplit("' ", 1)
        fields = dict(p.split("\x02", 1) for p in meta.split("\x01") if p)
        if fields["f"].endswith("/nf_packet_ctrl.sv"):
            kind = fields["page"].split("/")[0]
            totals[kind] += 1
            hits[kind] += int(value) > 0
for kind in ("v_line", "v_branch", "v_toggle"):
    if not totals[kind] or hits[kind] != totals[kind]:
        raise SystemExit(f"Review {kind} coverage {hits[kind]}/{totals[kind]}")
stats["code_coverage"] = {k: f"{hits[k]}/{n}" for k, n in totals.items()}
(report / "coverage.json").write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n")
synth = (build / "synth.log").read_text()
(report / "synthesis.txt").write_text(synth[synth.rindex("=== nf_packet_ctrl ==="):].split("End of script")[0].rstrip() + "\n")
print({k: v for k, v in stats.items() if k != "hits"})
