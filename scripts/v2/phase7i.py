"""Check all sixteen network events or the Phase 7H baseline."""
import argparse
from run import BUILD, REPORT, TOP, sim

parser = argparse.ArgumentParser()
action = parser.add_mutually_exclusive_group()
action.add_argument('--baseline', action='store_true')
action.add_argument('--synth', action='store_true')
args = parser.parse_args()
if args.synth:
    from map import measure
    dest = REPORT/'phase7i'
    dest.mkdir(exist_ok=True, parents=True)
    measure('P6', TOP, label='extended_pmu', dest=dest,
            overrides='-set NETWORK 1 -set ENABLE_WATCHDOG_SELECT 1 -set ENABLE_EXTENDED_PMU 1')
else:
    work = BUILD/'phase7i'/('baseline' if args.baseline else 'select')
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on',
               'NETWORK=1','LINK_DEPTH=1','B_VCS=2','REUSE=1',
               'WATCH_SELECT=1',f'EXTENDED_PMU={int(not args.baseline)}','MODULE=test_network']
    if not sim('P6', work, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(key in line for key in ('extended PMU=', 'latency=', 'seed=', 'TESTS=', 'fairness=', 'reuse=')):
            print(line.strip())
