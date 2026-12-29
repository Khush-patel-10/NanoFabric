# Tiny Tapeout simulation

The active bench checks the P6 V2 wrapper through TT pins. It exercises all four policies, checks transfers against the Python packet and credit models, and reads the PMU. The original test.py remains available for the V1 interface in commit 5e26cdc.

Run `make` here with Icarus for the RTL path. The hosted ttihp27a gate-level job uses `GATES=yes make` with gate_level_netlist.v and the IHP cell models. Keep the model and verification directories in the checkout. The hosted run produces results.xml and tb.vcd.
