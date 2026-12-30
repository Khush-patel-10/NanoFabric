# Phase 7K credit consistency

[GPIO status](../../../docs/v2/link.md#phase-7a-error-reporting). Mapped detector inputs trace to four distinct sender credit FFs and four receiver count FFs. Three XNORs and one XOR survive ABC polarity optimization. Their fanout ends at sticky status and the PMU event counter/overflow. No router or handshake sinks. Zero Yosys SCCs.

7J → 7K gives 163 → 164 FF, 1418 → 1427 cells, 19451.39 → 19694.56 µm² (+243.17), 5.347 → 5.292 ns ABC from reset. Mapped reset/inverse loads 64/59, peak other non-clock load 24. Applying 7I constant or proportional physical overhead estimates 94.54–94.70% core utilization. Incremental physical cost estimated at 243–338 µm². Hosted timing and utilization remain pending.

Run `python3 scripts/v2/phase7k.py` for the pin comparison or add `--synth` to map. All 8472 sampled edges matched 7J. Seeds 11 and 29 delivered 704 packets / 1760 flits total. All routes, modes, reuse, watchdogs, 16 events and management passed. Local and remote throughput 2 aggregate flits/clock (fixed VC0, fixed VC1 and alternating), minimum latency 1/2 clocks with next-edge external returns. Only exercised two-state stimuli compared.

Simulation-only forces on four credit and four occupancy FFs passed, including clear collisions, PMU and disabled controls. Reproduce at this checkpoint from the repository root.

```bash
mkdir -p build/v2/phase7k/inject
verilator --binary --timing -j 3 --top-module tb_fault --Mdir build/v2/phase7k/inject verification/unit/v2/tb_fault.sv src/{nf_crossbar,nf_v2_*,tt_um_nanofabric_v2}.sv
build/v2/phase7k/inject/Vtb_fault
```
