# V2 physical feasibility checkpoint

The submission targets tt_um_nanofabric_v2 at 50 MHz on one IHP SG13G2 tile. The P6 defaults are two inputs and outputs, three-bit flits, two VCs, FIFO depth one, two credits per output VC, two-bit weights and three-bit ages. WRR, QoS, adaptive arbitration, aging, runtime configuration and the PMU are enabled. The cycle counter and both event counters are eight bits.

Run `python3 scripts/v2/stage.py --check` from the repository root. The script expands the shared parameter header in two files, checks the defaults, lints and elaborates the seven listed sources, and compares the resulting overlay to the submission. Use `--publish` only to refresh those files after a reviewed RTL change. The tag v1.0-physical-baseline preserves V1. The V1-only sources still present in src are outside the V2 file list.

The push trigger in .github/workflows/gds.yaml starts ttihp27a with LibreLane 3.0.17. The hosted flow resolves the PDK. Check its revision against the [local mapping](../reports/v2/phase6/P6_pmu_tt_um_nanofabric_v2.txt). Retain the precheck, gate-level test and viewer jobs.

## Retrieve the run

After pushing the checkpoint branch and once the run appears, use GitHub CLI from the same checkout.

```bash
run_id=$(gh run list --workflow gds.yaml --commit "$(git rev-parse HEAD)" --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$run_id"
gh run download "$run_id" --dir "build/v2/hosted/$run_id"
```

Record the commit, resolved clock constraints, die and core geometry, placement rows and actual utilization. Compare mapped and final cell inventories, including CTS, repair, tap, filler and decap cells. Check congestion overflow, route violations, extracted setup and hold WNS/TNS by corner, unconstrained paths, DRC, LVS and precheck. Distinguish skipped checks from clean reports. Estimate usable headroom from legal placement sites, routing and timing margins together. The 60% placement density setting and synthesis figures alone cannot establish physical feasibility.
