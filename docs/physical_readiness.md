# V2 physical feasibility checkpoint

The submission targets tt_um_nanofabric_v2 at 50 MHz on one IHP SG13G2 tile. The P6 defaults are two inputs and outputs, three-bit flits, two VCs, FIFO depth one, two credits per output VC, two-bit weights and three-bit ages. WRR, QoS, adaptive arbitration, aging, runtime configuration and the PMU are enabled. The cycle counter and both event counters are eight bits. Phase 7A enables passive error reporting. Phase 7B enables runtime VC count, QoS mapping and diagnostic reads.

Run `python3 scripts/v2/stage.py --check` from the repository root. The script expands the shared parameter header in two files, checks the defaults, lints and elaborates the seven listed sources, and compares the resulting overlay to the submission. Use `--publish` only to refresh those files after a reviewed RTL change. The tag v1.0-physical-baseline preserves V1. The V1-only sources still present in src are outside the V2 file list.

The push trigger in .github/workflows/gds.yaml starts ttihp27a with LibreLane 3.0.17. The hosted flow resolves the PDK. Check its revision against the [local mapping](../reports/v2/phase7c/P6_watchdog_tt_um_nanofabric_v2.txt). Retain the precheck, gate-level test and viewer jobs.

## Phase 7A clock tree experiment

Phase 6 commit 9d71d97, run 52461181145. The final DEF shows clknet_0_clk connecting sg13g2_buf_16 pin clkbuf_0_clk/X to sixteen level-four buffer inputs. The SDC design limit is 10. All three SG13G2 Liberty defaults and final checks.rpt limits are 8. Stage 35 clustered 116 sinks using automatic spacing. The leaf sink count did not constrain the number of root branches.

The [OpenROAD spacing option](https://openroad.readthedocs.io/en/latest/main/openroad/cts/README.html) is passed through LibreLane 3.0.17 via CTS_DISTANCE_BETWEEN_BUFFERS. Try 60 µm, below the previous first two levels' cumulative 75.6 µm (four 18.9 µm segments). This aims to buffer before the 16-way split. Inspect the hosted CTS command, final DEF and all three STA checks. Require no fanout violations and review skew, hold, setup, utilization, routing and signoff again. Spacing cannot guarantee fanout.

## Phase 7B checkpoint

Run 52464488673 (7A, ad7ced1) reduced root fanout to four with no electrical violations. Retain 60 µm spacing and the 20 ns clock. The 7B map adds 974.26 µm². Scaling by the previous incremental physical-to-mapped ratio (782/654.66) suggests 1,164 µm² extra and 74.09% utilization. Using the whole 7A ratio (20,279.50/13,744.08) suggests 1,438 µm² and 75.04%. Neither scenario is a physical result or bound. Inspect the slow-corner uio_in[0] to uo_out[6] path in particular. The longest combinational chain in the local mapped netlists between those pins grew from 24 to 25 cells. Check extracted slack, clock fanout and routing before accepting this configuration.

## Phase 7C checkpoint

Production defaults enable dynamic capacity and four independent three-bit watchdogs. The wrapper maps at 16,978.78 µm² (+2,260.44 over 7B). Applying the two historical ratios above to cumulative growth since 7A gives 83.4% and 86.6% estimated utilization. No 7B or 7C placement is assumed. The 95% experimental ceiling is not a placement target. Check actual congestion, skew, hold repairs, clock fanout, GPIO setup and signoff before acceptance.

## Retrieve the run

After pushing the checkpoint branch and once the run appears, use GitHub CLI from the same checkout.

```bash
run_id=$(gh run list --workflow gds.yaml --commit "$(git rev-parse HEAD)" --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$run_id"
gh run download "$run_id" --dir "build/v2/hosted/$run_id"
```

Record the commit, resolved clock constraints, die and core geometry, placement rows and actual utilization. Compare mapped and final cell inventories, including CTS, repair, tap, filler and decap cells. Check congestion overflow, route violations, extracted setup and hold WNS/TNS by corner, unconstrained paths, DRC, LVS and precheck. Distinguish skipped checks from clean reports. Estimate usable headroom from legal placement sites, routing and timing margins together. The 60% placement density setting and synthesis figures alone cannot establish physical feasibility.
