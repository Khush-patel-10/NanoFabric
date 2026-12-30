# Phase 7I network PMU

[Event IDs and GPIO sequence](../../../docs/v2/link.md#network-pmu). The extra selector bit indexes pairs of transfer pulses before a shared incrementer. Endpoint final flags and link FIFO releases classify completions without tracking packet origin in registers.

| TT wrapper | FF | Mapped cells | Liberty µm² | ABC ns |
|---|---:|---:|---:|---:|
| 7H | 162 | 1378 | 19460.91 | 5.627 |
| 7I | 163 | 1430 | 19812.57 | 6.243 |

Mapped selector fanout reaches PMU state and UO readback only. Zero Yosys SCCs. ABC starts at uio_in[1]. Relative to 7H, +351.65 µm² synthesized. Applying the absolute or proportional overhead of 7F-B projects 93.55–94.64% core use and +352–486 µm² physical cost. Hosted timing, layout and GLS remain unverified.

Run `python3 scripts/v2/phase7i.py` for extended GPIO verification, `--baseline` for 7H compatibility or `--synth` for mapping. Both pin regressions passed. Directed checks covered all selectors including faults, two concurrent link stalls counted once, 258 replacements wrapping to 2, pause, freeze, resume, clear, reset and selector changes. The shared hosted test uses the same GPIO cases.

| Build | Seeds | Data cycles per seed | Total random packets / flits |
|---|---|---|---|
| Extended | 11, 29 | 1490, 975 | 704 / 1760 |
| Legacy | 11, 29 | 903, 594 | 448 / 1120 |

No scoreboard mismatches. Fixed VC0, fixed VC1 and alternating remote streams sustained one flit per direction per clock with two external credits and next-edge returns. Minimum local and remote latencies were one and two clocks respectively.
