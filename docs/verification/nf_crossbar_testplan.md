# Phase 5 verification

From the repository root run `make crossbar` for all widths. Use `bash scripts/crossbar.sh 4` for one build. Run `make ihp` for technology mapping. Raw simulator logs, XML, counters, cone checks and synthesis logs reside under `build/crossbar/wN`.

## Stimulus and checking

Cocotb drives both words and selections together and waits 1 ns to sample settled binary outputs. No clock or sequential test harness is used. The Python model indexes the tuple (zero, A, B, A OR B). The scoreboard compares both outputs on every vector and checks stability when an unchanged selection has unchanged selected sources. It reports vector, width, phase, seed where applicable, inputs, expected and observed words, bit differences and prior stimulus.

| Cases | Verification |
|---|---|
| XBAR-001–008, 012–014, 016 | Enumerate every (A,B,selector pair) for each width. A bitmap indexed by the packed vector rejects repeats and detects omissions. Both idle, four singles, straight, crossed, all duplicate and multi-hot cases are checked. |
| XBAR-009–011, 017–021, 024–025 | For each selection drive zero, all ones, walking bits and complements, equal words and unselected-source perturbations. Exercise fixed data with evolving selectors and fixed selectors with evolving data. |
| XBAR-022–023 | Apply each previous/current selector pair as two consecutive settled observations with A all ones and B zero. Check every legal/illegal transition including self-transitions. |
| XBAR-015 | Ten deterministic seeds per width, 5,000 vectors each. Seeds 0 and 5 sample all encodings, 1 and 6 legal, 2 and 7 straight/crossed, 3 and 8 idle-heavy, 4 and 9 illegal. Seed 5 holds selection for 32 vectors, seed 6 holds data for 32 vectors, seed 9 uses complementary words. |

## Coverage

Combined encoding is 4 × out0_sel + out1_sel. Legal encodings are 0, 1, 2, 4, 6, 8 and 9. Duplicate encodings are 5 and 10. All other encodings are multi-hot. Each encoding must hit every data pair exactly once during the exhaustive phase. Only that phase contributes to selection counts, legal source × destination × value, route × activity, duplicate × value and multi-hot location × input relationship. Activity derives from selectors so a selected zero word counts as active. The ordered transition matrix is collected separately.

At width one any two binary inputs are either equal or complementary. The third relationship is unreachable for each of the three multi-hot locations. No other pattern exclusions are required. Counters with no instrumentation are reported as N/A. Every emitted RTL counter must be hit.

Generic synthesis uses Yosys check, zero strongly connected components, a combinational cell allowlist and exact fan-in tracing. For each output bit, the required input set contains only its two corresponding data bits and both bits of its own selector. This is structural netlist analysis. No formal verification or gate-level simulation is used.
