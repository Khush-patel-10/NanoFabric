# NanoFabric

Phase 1 implements the synchronous input FIFO for a 4-bit packet router targeting one IHP SG13G2 Tiny Tapeout tile. No router integration is included.

## Run from the repository root

Requires Bash, GNU Make, Python, Cocotb 1.9.2, Verilator 5.020, a C++ build toolchain and Yosys 0.33. These are the versions used for verification. Only the IHP mapping target needs the PDK.

| Command | Purpose |
|---|---|
| `make smoke` | Run directed traffic on the default 4-bit, two-entry FIFO |
| `make regression JOBS=3` | Run all 12 configurations and generate coverage reports |
| `make lint` | Lint each configuration with Verilator warnings enabled |
| `make synth` | Run generic Yosys synthesis and structural checks |
| `make check` | Run FIFO lint, synthesis and regression |

The simulator writes raw logs, XML and Verilator counters under `build/`. Summaries and functional bin counts go to [reports/nf_fifo](reports/nf_fifo/). A failed run may leave earlier summaries in place. Check the command exit status.

- [FIFO interface and timing](docs/architecture/nf_fifo_spec.md)
- [Verification plan](docs/verification/nf_fifo_testplan.md)
- [Regression matrix](reports/nf_fifo/regression/matrix.csv)

## Phase 2 — Packet controller

Run `make packet` for standalone lint, generic synthesis, directed and random Cocotb tests, and coverage checks. See the [controller contract](docs/architecture/nf_packet_ctrl_spec.md), [test plan](docs/verification/nf_packet_ctrl_testplan.md), [coverage counts](reports/nf_packet_ctrl/coverage.json) and [synthesis summary](reports/nf_packet_ctrl/synthesis.txt).

## Phase 3 — Packet-level round-robin arbiter

Run `make arbiter` for standalone lint, generic synthesis, Cocotb regression and coverage checks. Run `make ihp` for comparable Yosys mapping of the standalone modules. Mapping reads the SG13G2 PDK at `.eda/pdks/ihp-sg13g2` and checks the pinned revision. Run `make regression` and `make packet` for the earlier module regressions.

- [Arbitration contract](docs/architecture/nf_arbiter_spec.md)
- [Verification plan](docs/verification/nf_arbiter_testplan.md)
- [Phase 3 closure](reports/nf_arbiter/closure.md)
- [Cumulative synthesis results](reports/ihp_summary.csv)

## Phase 4 — Output credit controller

Run `make credit` for lint, generic synthesis, combinational fan-in checks and Verilator/Cocotb regressions at depths 1, 2, 3, 4 and 8. Run `make ihp` to map all five variants and refresh the standalone resource totals. The cumulative estimate uses two depth-two instances. No integration is included.

- [Protocol and synchronous reset](docs/architecture/nf_credit_ctrl_spec.md)
- [Verification methodology and seeds](docs/verification/nf_credit_ctrl_testplan.md)
- [Regression matrix](reports/nf_credit_ctrl/regression.csv)
- [Legal and defensive coverage](reports/nf_credit_ctrl/coverage.json)
- [Generic synthesis](reports/nf_credit_ctrl/synthesis.txt)
- [IHP mapping sweep](reports/nf_credit_ctrl/ihp_matrix.csv)
- [Phase 4 closure](reports/nf_credit_ctrl/closure.md)

## Phase 5 — Combinational crossbar

Run `make crossbar` for lint, structural checks, generic synthesis and exhaustive plus randomized tests at widths 1, 4 and 8. Run `make ihp` for the IHP mapping sweep. The [cumulative CSV](reports/ihp_summary.csv) gives per-instance metrics on module rows and weighted metrics on the total row. It uses two of each earlier module and exactly one 4-bit crossbar.

- [Routing rules and illegal selections](docs/architecture/nf_crossbar_spec.md)
- [Verification plan](docs/verification/nf_crossbar_testplan.md)
- [Simulation matrix](reports/nf_crossbar/regression.csv)
- [Coverage and seeds](reports/nf_crossbar/coverage.json)
- [Structural and generic synthesis results](reports/nf_crossbar/synthesis.txt)
- [IHP width sweep](reports/nf_crossbar/ihp_matrix.csv)
- [Closure report](reports/nf_crossbar/closure.md)

## Phases 6–7 — Router and Tiny Tapeout wrapper

Run `make -j2 router wrapper` for RTL regressions and `make integrated-ihp` for flattened mapping. See [GPIO and interface](docs/architecture/router.md), [verification](docs/verification/router.md) and [results](reports/router/closure.md).

## Phases 8–9 — System verification and targeted mutation

Use `make -j2 router wrapper` for the extended baseline, then `make mutations` for temporary RTL fault injection. See [verification closure](reports/closure/closure.md) and [mutation evidence](reports/closure/mutations.csv).
