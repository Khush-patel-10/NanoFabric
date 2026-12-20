"""Single-edit, temporary Verilator builds. Only assertion failures count as detections."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

root = Path.cwd()
report = root / "reports/closure"
report.mkdir(parents=True, exist_ok=True)
build = root / "build/closure"
build.mkdir(parents=True, exist_ok=True)
mutations = {
    "routing": ("nf_packet_ctrl", "is_header ? in_flit[3]", "is_header ? ~in_flit[3]"),
    "early_unlock": ("nf_arbiter", "else if (completion)", "else if (completion || (locked && transfer))"),
    "fairness": ("nf_arbiter", "rr_priority <= grant[0]", "rr_priority <= 1'b0"),
    "credit_underflow": ("nf_credit_ctrl", "tx_accept && !credit_return", "tx_req && !credit_return"),
    "payload_count": ("nf_packet_ctrl", "remaining - 1'b1", "remaining - 3'd2"),
    "fifo_corruption": ("nf_fifo", "mem[wr_ptr] <= in_data", "mem[wr_ptr] <= in_data ^ DATA_WIDTH'(1)"),
    "duplicate_transfer": ("nanofabric_router", "req[1] = request_valid &  dest", "req[1] = request_valid"),
}


def snapshot():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path("rtl").glob("*.sv")}


def run(name):
    module, old, new = mutations[name]
    with tempfile.TemporaryDirectory(dir=build, prefix=name) as temp:
        work = Path(temp)
        sources = []
        for src in sorted(Path("rtl").glob("*.sv")):
            copy = work / src.name
            shutil.copyfile(src, copy)
            sources.append(str(copy))
        path = work / (module + ".sv")
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(name)
        path.write_text(text.replace(old, new))
        log = build / (name + ".log")
        cmd = ["make", "-f", str(root/"verification/unit/router/Makefile"), "sim",
               f"ROOT={root}", "TOPLEVEL=tt_um_nanofabric", "BUILD_ARGS=-j2",
               "VERILOG_SOURCES=" + " ".join(sources)]
        with log.open("w") as out:
            result = subprocess.run(cmd, cwd=work, stdout=out, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        xml = work / "results.xml"
        cases = ET.parse(xml).findall(".//testcase") if xml.exists() else []
        message = log.read_text()
        status, evidence = "invalid", "inspect compilation or simulator log"
        if len(cases) == 1 and cases[0].find("failure") is not None:
            failure = re.search(r"^\s*AssertionError[^\n]*", message, re.M)
            if failure:
                status = "detected"
                evidence = failure.group().strip()[:180]
        elif len(cases) == 1 and not len(cases[0]) and not result.returncode:
            status, evidence = "survived", "full simulation passed"
        print(name, status, flush=True)
        return [name, module, old, new, status, evidence]


before = snapshot()
with ThreadPoolExecutor(max_workers=3) as executor:
    rows = list(executor.map(run, mutations))
if before != snapshot():
    raise SystemExit("Source RTL changed during campaign")
with (report/"mutations.csv").open("w", newline="") as out:
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["mutation", "module", "original", "replacement", "status", "evidence"])
    writer.writerows(rows)
if any(row[4] != "detected" for row in rows):
    raise SystemExit("Review mutation results")
