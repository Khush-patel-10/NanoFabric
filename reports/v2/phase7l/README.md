# Phase 7L experimental first-fault capture

[Priority and register map](../../../docs/v2/link.md#phase-7l-first-fault). Five FFs store the first source. Nonzero means valid. The shared index encoder uses existing router alarms, mismatch bits and timer trips. The mapped capture register only drives itself and UO readback. The four credit comparators feed sticky, event and capture state. Zero Yosys SCCs.

7K → 7L gives 164 → 169 FF, 1427 → 1482 cells, 19694.56 → 20545.25 µm² (+850.69), 5.292 → 5.091 ns ABC from reset. Mapped reset/inverse loads 67/64, peak other non-clock load 27. Applying 7I absolute or proportional overhead projects 97.64–98.62% utilization (+851–1182 µm² versus 7K). This exceeds the planning budget and may breach 98%. Prefer 7K pending actual hosted results. No local hardening.

Run `python3 scripts/v2/phase7l.py` for the GPIO comparison or add `--synth` for mapping. Across 8538 rising edges the legacy interfaces matched 7J. On A5/A6 only, the reference receives A0 to preserve the pause without raising its unsupported-command alarm. Cocotb checks the new read data and handshake comparison continues. This is a sampled two-state test. The same GPIO cases are in the hosted test, pending execution.

Seeds 11/29 delivered 704 packets and 1760 flits total. No scoreboard failures. All routes, four modes, simultaneous reuse, configuration, all 16 PMU events and eight watchdog identities passed. Fixed and alternating VCs sustained two aggregate flits/clock with two external credits and next-edge returns. Minimum local/remote latency 1/2 clocks.

GPIO tests checked malformed, unsupported, busy, disabled VC and excess alarms, clear collisions, retention, reset, watchdog priority and group changes. Simulation-only forces checked all four allocation alarms and eight credit corruptions, including simultaneous causes, PMU and disabled behavior. Each feature also linted independently disabled. Verilator 5.020 optimized through forced handshake aliases in the first injection runs. Disable dataflow optimization only in this force bench to propagate the overrides. Normal RTL comparison and synthesis keep their original settings.

```bash
mkdir -p build/v2/phase7l/inject
verilator --binary -fno-dfg --timing -j 3 --top-module tb_fault --Mdir build/v2/phase7l/inject verification/unit/v2/tb_fault.sv src/{nf_crossbar,nf_v2_*,tt_um_nanofabric_v2}.sv
build/v2/phase7l/inject/Vtb_fault
```
