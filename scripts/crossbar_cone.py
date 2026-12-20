"""Check bit dependencies of the Yosys combinational network without simulation."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

module = json.loads(Path(sys.argv[1]).read_text())["modules"]["nf_crossbar"]
width = int(sys.argv[2])
ports = module["ports"]
expected = {f"{side}{idx}_flit": (direction, width)
            for side, direction in (("in", "input"), ("out", "output")) for idx in range(2)}
expected.update({f"out{i}_sel": ("input", 2) for i in range(2)})
actual = {name: (p["direction"], len(p["bits"])) for name, p in ports.items()}
if actual != expected or module.get("memories"):
    raise SystemExit(f"Unexpected interface or storage: {actual}")
sources = {b: (name, i) for name, port in ports.items() if port["direction"] == "input"
           for i, b in enumerate(port["bits"])}
gates = Counter()
drivers = {}
for cell in module["cells"].values():
    kind = cell["type"]
    if kind not in {"$_"+op+"_" for op in ("AND", "OR", "NAND", "NOR", "ANDNOT",
                                            "ORNOT", "NOT", "BUF", "MUX", "XOR", "XNOR")}:
        raise SystemExit(f"Unexpected cell {kind}")
    gates[kind] += 1
    pins = cell["connections"]
    drivers[pins["Y"][0]] = [b for pin, bits in pins.items() if pin != "Y" for b in bits]


@lru_cache(None)
def fanin(bit):
    if bit in sources:
        return {sources[bit]}
    if isinstance(bit, str):
        return set()
    return set().union(*(fanin(b) for b in drivers[bit]))


for dest in range(2):
    for i, bit in enumerate(ports[f"out{dest}_flit"]["bits"]):
        goal = {("in0_flit", i), ("in1_flit", i), (f"out{dest}_sel", 0), (f"out{dest}_sel", 1)}
        if fanin(bit) != goal:
            raise SystemExit(f"Incorrect cone for output {dest} bit {i}: {fanin(bit)}")
print(f"PASS width {width}, {2*width} exact bit cones, {sum(gates.values())} combinational cells")
print("FF=0 latches=0 memories=0")
