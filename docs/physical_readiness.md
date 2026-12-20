# Tiny Tapeout hosted-flow readiness

Configuration follows the official Tiny Tapeout IHP Verilog template (`info.yaml`, `src/`, YAML schema version 6) and its `ttihp27a` workflow action. The hosted GDS job requests `ihp-sg13g2` and pins LibreLane 3.0.17, which is the version selected by the official action for that PDK. The local verification/mapping baseline used SG13G2 revision `c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c`; the action resolves its PDK through its bundled LibreLane/Ciel flow on the hosted runner. The action does not expose a PDK-revision input, so this workflow does not independently pin the Ciel revision.

All seven `src/*.sv` files are byte-identical copies of the verified `rtl/*.sv` baseline. `rtl/` remains the source of record. The wrapper GPIO assignments match [router interface documentation](architecture/router.md). `clock_hz: 0` leaves frequency unspecified because no target frequency has been validated; timing reports from the hosted flow must be reviewed before claiming a clock target.

The workflow uses GitHub-hosted `ubuntu-26.04` runners. It runs GDS, Tiny Tapeout precheck, gate-level test, and viewer jobs. Physical implementation is not run locally. No custom SDC is added: the current design has a clock input, but an arbitrary frequency constraint would be unsupported by timing evidence.

## First GitHub setup and run

After creating an empty GitHub repository named `NanoFabric` under the desired account, from the project root:

```sh
git remote add origin https://github.com/<OWNER>/NanoFabric.git
git push -u origin master
```

The `push` starts the workflow automatically. To rerun it manually after the workflow is present on GitHub:

```sh
gh workflow run gds.yaml --repo <OWNER>/NanoFabric --ref master
gh run list --repo <OWNER>/NanoFabric --workflow gds.yaml
gh run watch --repo <OWNER>/NanoFabric <RUN_ID>
```

Download the `GDS_logs`, `tt_submission`, and `gds_render` artifacts from the completed run using the GitHub Actions UI or `gh run download <RUN_ID> --repo <OWNER>/NanoFabric`.
