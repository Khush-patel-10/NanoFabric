"""Phase 7D pin regression or one wrapper map, isolated from Phase 7C reports."""
import argparse
from run import BUILD, REPORT, TOP, sim

parser = argparse.ArgumentParser()
parser.add_argument('--baseline', action='store_true', help='Standalone Phase 7C regression')
parser.add_argument('--synth', action='store_true', help='Map the production network')
args = parser.parse_args()
if args.synth:
    from map import measure
    dest = REPORT/'phase7d'
    dest.mkdir(exist_ok=True, parents=True)
    measure('P6', TOP, label='network', overrides='-set NETWORK 1 -set ENABLE_CREDIT_REUSE 0 -set B_VCS 1 -set LINK_DEPTH 1', dest=dest)
else:
    work = BUILD/'phase7d'/('baseline' if args.baseline else 'network')
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on']
    options += ['MODULE=test_policy'] if args.baseline else ['NETWORK=1','LINK_DEPTH=1','MODULE=test_network']
    if not sim('P6', work, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(key in line for key in ('latency=', 'seed=', 'TESTS=')):
            print(line.strip())
