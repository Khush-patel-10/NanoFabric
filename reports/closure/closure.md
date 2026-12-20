# Phases 8–9 verification closure

**PASS** for the 24-seed system campaign and seven targeted single-edit mutants. Reproduce with `make -j2 router wrapper`, then `make mutations`. Check preservation with `sha256sum -c reports/closure/original.sha256`.

## System results

The previous 68 goals covered basic packet paths but did not explicitly cross both-output exhaustion with reset or recovery, or isolated stalls with independent progress. The [extended plan](../../docs/verification/router.md) adds 16 goals, separate ingress packet assembly, per-source ordering across destination changes and independent per-output balances.

The [router](../router/nanofabric_router.json) and [wrapper](../router/tt_um_nanofabric.json) ran identical traffic, seeds 0–23. Per top, 166,781 cycles accepted 56,530 flits, delivered 56,471 and flushed 59 queued flits at reset. The scoreboard reconstructed 12,522 complete packets. There were 5,905 packet fairness checks, 7,295 dual-transfer cycles (3,747 straight and 3,548 crossed), 329 simultaneous packet completions and 931 paired returns with both outputs blocked. The dual_pop bins count individual pops, two per concurrent cycle.

Both tops hit 84/84 goals, 13/13 line and 18/18 branch points. Toggles were 159/159 and 194/202. The eight unhit wrapper points are the unused, tied-low uio_out[3:0] and fixed input-direction uio_oe[3:0]. Direction and unused output values were checked each cycle. No other observed point was excluded.

## Mutation results

All seven temporary wrapper builds compiled and failed on directed assertions before the randomized phase. Each stopped at the first failure. [Mutations and evidence](mutations.csv) list exact edits. Cycles are zero-based.

| Fault | Cycle | First check |
|---|---:|---|
| Header route inversion | 4 | GPIO handshake |
| Premature unlock | 13 | GPIO handshake |
| Fixed priority | 35 | GPIO handshake |
| Unaccepted decrement | 23 | Internal credit availability |
| Payload decrement by two | 14 | GPIO handshake |
| FIFO bit flip | 4 | Output word |
| Duplicate request | 4 | GPIO handshake |

Detected 7/7. Zero survivors, invalid builds or equivalent exclusions. The score applies only to these edits. All seven original RTL SHA-256 values matched and temporary copies were removed.
