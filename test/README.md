# Tiny Tapeout simulation

`make` runs the packet regression against the seven RTL files in `../src`.
The `test` module uses only the `tt_um_nanofabric` GPIO interface and reuses
`verification/models/router_model.py` and the independent router scoreboard.

The official `ttihp27a` workflow downloads the hardened netlist as
`gate_level_netlist.v`, installs Icarus 13 and the IHP SG13G2 cell models, then
runs `GATES=yes make`. `test/requirements.txt` pins Cocotb 1.8.0 for that
workflow. The bench writes `results.xml` and `tb.vcd`; the workflow uploads
these outputs. Run locally with an existing IHP PDK using:

```sh
PDK_ROOT=/path/to/pdk-root PDK=ihp-sg13g2 GATES=yes make
```
