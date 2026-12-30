"""One dual-VC link profile per invocation. Keep prior reports independent."""
import argparse
from run import BUILD, REPORT, TOP, sim

parser = argparse.ArgumentParser()
parser.add_argument('profile', choices=['A','B','7E'])
parser.add_argument('--synth', action='store_true')
args = parser.parse_args()
depth = 1 if args.profile == 'B' else 2
vcs = 1 if args.profile == '7E' else 2
if args.synth:
    from map import measure
    dest = REPORT/'phase7f'
    dest.mkdir(exist_ok=True, parents=True)
    measure('P6', TOP, label='dual_'+args.profile,
            overrides=f'-set NETWORK 1 -set ENABLE_WATCHDOG_SELECT 0 -set ENABLE_CREDIT_REUSE 0 -set B_VCS {vcs} -set LINK_DEPTH {depth}', dest=dest)
else:
    work = BUILD/'phase7f'/args.profile
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on',
               'NETWORK=1',f'LINK_DEPTH={depth}',f'B_VCS={vcs}','MODULE=test_network']
    if not sim('P6', work, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(key in line for key in ('latency=', 'seed=', 'TESTS=', 'fairness=')):
            print(line.strip())
