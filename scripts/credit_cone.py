"""Trace Yosys generic combinational fan-in, stopping at register outputs."""
import json
from pathlib import Path
import sys

mod = json.loads(Path(sys.argv[1]).read_text())["modules"]["nf_credit_ctrl"]
sources = {bit: name for name, p in mod["ports"].items() if p["direction"] == "input"
           for bit in p["bits"]}
drivers = {}
for cell in mod["cells"].values():
    if "DFF" in cell["type"]:
        for bit in cell["connections"]["Q"]:
            sources[bit] = "state"
        continue
    inputs = [b for pin, bits in cell["connections"].items()
              if cell["port_directions"][pin] == "input" for b in bits]
    for pin, bits in cell["connections"].items():
        if cell["port_directions"][pin] == "output":
            for bit in bits:
                drivers[bit] = inputs

for output in ("tx_accept", "credit_available"):
    pending = list(mod["ports"][output]["bits"])
    seen, cone = set(), set()
    while pending:
        b = pending.pop()
        if b in seen or isinstance(b, str):
            continue
        seen.add(b)
        if b in sources:
            cone.add(sources[b])
        else:
            pending.extend(drivers[b])
    expected = {"rst_n", "state"}
    if output == "tx_accept":
        expected.add("tx_req")
    if cone != expected:
        raise SystemExit(f"Unexpected fan-in for {output}: {cone}")
    print(output, sorted(cone))
