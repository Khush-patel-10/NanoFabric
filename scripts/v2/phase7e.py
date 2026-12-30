"""Pin-level link checks at either depth, or one production TT wrapper map."""
import argparse
from run import BUILD, REPORT, TOP, sim

args = argparse.ArgumentParser()
mode = args.add_mutually_exclusive_group()
mode.add_argument('--baseline', action='store_true', help='Use Phase 7D link depth')
mode.add_argument('--synth', action='store_true', help='Map the depth-two network')
opts = args.parse_args()
if opts.synth:
    from map import measure
    dest = REPORT/'phase7e'
    dest.mkdir(exist_ok=True, parents=True)
    measure('P6', TOP, label='full_link', overrides='-set NETWORK 1 -set B_VCS 1 -set LINK_DEPTH 2', dest=dest)
else:
    depth = 1 if opts.baseline else 2
    work = BUILD/'phase7e'/f'link{depth}'
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on',
               'NETWORK=1',f'LINK_DEPTH={depth}','MODULE=test_network']
    if not sim('P6', work, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(key in line for key in ('latency=', 'seed=', 'TESTS=')):
            print(line.strip())
