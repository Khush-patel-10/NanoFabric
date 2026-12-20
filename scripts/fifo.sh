#!/bin/bash
set -euo pipefail
export ROOT=$PWD WIDTH=$1 DEPTH=$2 MODE=$3 PYTHONDONTWRITEBYTECODE=1
dir=build/w$1d$2
if [ "$MODE" = smoke ]; then dir=build/smoke; fi
mkdir -p "$dir"
cd "$dir"
make -f "$ROOT/verification/unit/nf_fifo/Makefile" sim >"$MODE.log" 2>&1 || { tail -25 "$MODE.log"; exit 1; }
python3 - <<'PY'
import xml.etree.ElementTree as ET
root = ET.parse("results.xml")
if not root.findall(".//testcase") or any(root.findall(".//" + x) for x in ("failure", "error", "skipped")):
    raise SystemExit("Cocotb failure, inspect simulation log")
PY
