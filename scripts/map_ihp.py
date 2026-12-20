"""Compare default standalone modules using the same SG13G2 corner and ABC flow."""
import argparse
import csv
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--integrated", action="store_true")
integrated = parser.parse_args().integrated
rev = "c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c"
root = Path(".eda/pdks/ihp-sg13g2")
if rev not in root.resolve().parts:
    raise SystemExit("Expected the pinned IHP revision")
cells = root / "libs.ref/sg13g2_stdcell"
lib = cells / "lib/sg13g2_stdcell_typ_1p20V_25C.lib"
lef = (cells / "lef/sg13g2_stdcell.lef").read_text()
sizes = {name: float(x)*float(y) for name, x, y in
         re.findall(r"^MACRO (\w+).*?\bSIZE ([.\d]+) BY ([.\d]+)", lef, re.M | re.S)}
build = Path("build/ihp")
build.mkdir(parents=True, exist_ok=True)
rows = []
credit_rows = []
crossbar_rows = []
instances = {"nf_fifo": 2, "nf_packet_ctrl": 2, "nf_arbiter": 2,
             "nf_credit_ctrl": 2, "nf_crossbar": 1}
configs = [(name, None, None) for name in ("nf_fifo", "nf_packet_ctrl", "nf_arbiter")]
configs.extend(("nf_credit_ctrl", "CREDIT_DEPTH", d) for d in (1, 2, 3, 4, 8))
configs.extend(("nf_crossbar", "DATA_WIDTH", w) for w in (1, 4, 8))
if integrated:
    configs = [(t, None, None) for t in ("nanofabric_router", "tt_um_nanofabric")]
for top, param, value in configs:
    sources = "rtl/*.sv" if integrated else f"rtl/{top}.sv"
    flatten = "-flatten" if integrated else ""
    suffix = {"DATA_WIDTH": "w", "CREDIT_DEPTH": "d", None: ""}[param]
    name = top if param is None else f"{top}_{suffix}{value}"
    override = f"chparam -set {param} {value} {top}" if param else ""
    default = value == {"DATA_WIDTH": 4, "CREDIT_DEPTH": 2, None: None}[param]
    flow = f"""
        read_liberty -lib -ignore_miss_func {lib}
        read_verilog -sv {sources}
        {override}
        synth -nordff {flatten} -top {top}
        scc -expect 0
        check -assert
        select -assert-none t:*LATCH*
        tee -o {build}/{name}.generic stat
        dfflibmap -liberty {lib}
        abc -liberty {lib}
        clean
        check -assert
        tee -o {build}/{name}.mapped stat -liberty {lib}
    """
    log = build / f"{name}.log"
    with log.open("w") as stream:
        subprocess.run(["yosys", "-Q", "-p", flow], stdout=stream, stderr=subprocess.STDOUT, check=True)
    generic = (build / f"{name}.generic").read_text()
    mapped = (build / f"{name}.mapped").read_text()
    gc, mc = [int(re.search(r"Number of cells:\s+(\d+)", text)[1]) for text in (generic, mapped)]
    ff = sum(map(int, re.findall(r"\$_\w*DFF\w*_\s+(\d+)", generic)))
    used = {name: int(n) for name, n in re.findall(r"^\s+(sg13g2_\w+)\s+(\d+)", mapped, re.M)}
    area = float(re.search(r"Chip area .*?:\s+([.\d]+)", mapped)[1])
    if sum(used.values()) != mc or sum(n for k,n in used.items() if k.startswith("sg13g2_df")) != ff:
        raise SystemExit(f"Check mapping of {top}")
    footprint = round(sum(sizes[k]*n for k,n in used.items()), 6)
    warnings = sorted(set(re.findall("^Warning: .*", log.read_text(), re.M)))
    filename = "ihp.txt" if default else f"ihp_{suffix}{value}.txt"
    report = Path("reports") / top / filename
    if integrated:
        report = Path("reports/router") / f"{top}.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text((f"{name}\n" if param else "") + f"Revision {rev}\nLiberty {lib}\nLEF footprint {footprint} um^2\n" +
                      generic + mapped + "\n" + "\n".join(warnings) + "\n")
    row = [top, ff, gc-ff, gc, mc-ff, mc, area, footprint]
    if param == "CREDIT_DEPTH":
        if ff != value.bit_length():
            raise SystemExit(f"Unexpected FF count for {name}")
        credit_rows.append([value] + row[1:])
    elif param == "DATA_WIDTH":
        if ff or any(re.search(r"_(?:s?df|dl|lat)", k) for k in used):
            raise SystemExit(f"Storage cell in {name}")
        crossbar_rows.append([value] + row[1:])
    if default:
        rows.append(row)
    print(name, row[1:])

columns = ["ff", "generic_comb", "generic_total", "mapped_comb", "mapped_total",
           "liberty_um2", "lef_um2"]
if integrated:
    with open("reports/router/integrated.csv", "w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["top"] + columns)
        writer.writerows(rows)
    raise SystemExit(0)
with open("reports/nf_credit_ctrl/ihp_matrix.csv", "w", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["depth"] + columns)
    writer.writerows(credit_rows)

with open("reports/nf_crossbar/ihp_matrix.csv", "w", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["width"] + columns)
    writer.writerows(crossbar_rows)

if [row[0] for row in rows] != list(instances):
    raise SystemExit("Expected one default report per module")
with open("reports/ihp_summary.csv", "w", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["module", "instances"] + columns)
    for top, *metrics in rows:
        writer.writerow([top, instances[top]] + metrics)
    totals = [round(sum(row[i]*instances[row[0]] for row in rows), 6)
              for i in range(1, len(columns)+1)]
    writer.writerow(["total", sum(instances.values())] + totals)
