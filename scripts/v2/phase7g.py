"""Phase 7G TT GPIO regression and production map."""
import argparse
import json
from graphlib import TopologicalSorter
from run import BUILD, REPORT, TOP, sim


def check_map():
    """Trace physical cell pins. ABC can eliminate intermediate RTL net names."""
    data = json.loads((BUILD/'mapping'/f'reuse_{TOP}.json').read_text())['modules'][TOP]
    nets = data['netnames']
    edges = {}
    for cell in data['cells'].values():
        if cell['type'].startswith('sg13g2_df'):
            continue  # sequential cut
        ports = cell['port_directions']
        wires = cell['connections']
        inputs = {bit for k in wires if ports[k]=='input' for bit in wires[k] if isinstance(bit,int)}
        for name,bits in wires.items():
            if ports[name]=='output':
                for bit in bits:
                    edges[bit] = inputs
    order = list(TopologicalSorter(edges).static_order())
    print(len(edges), 'mapped combinational outputs, acyclic')
    gpio = nets['uio_out']['bits']
    for src,receiver in enumerate(('network.router_b','router')):
        for vc in (0,1):
            root = nets[f'{receiver}.queue[{2*src+vc}].fifo.count']['bits'][0]
            depth = {root:0}
            for bit in order:
                paths = [depth[b] for b in edges.get(bit,()) if b in depth]
                if paths:
                    depth[bit] = max(paths)+1
            # A released slot affects upstream acceptance, never the
            # opposite endpoint's ordinary egress decision.
            assert gpio[4+src] in depth and gpio[6+src] not in depth
            print('Source',src,'VC',vc,'receive occupancy to sender accept, gates',depth[gpio[4+src]])


parser = argparse.ArgumentParser()
action = parser.add_mutually_exclusive_group()
action.add_argument('--baseline', action='store_true')
action.add_argument('--synth', action='store_true')
action.add_argument('--check-map', action='store_true')
args = parser.parse_args()
if args.check_map:
    check_map()
elif args.synth:
    from map import measure
    dest = REPORT/'phase7g'
    dest.mkdir(exist_ok=True, parents=True)
    measure('P6', TOP, label='reuse', overrides='-set NETWORK 1 -set ENABLE_WATCHDOG_SELECT 0 -set ENABLE_CREDIT_REUSE 1', dest=dest)
    check_map()
else:
    work = BUILD/'phase7g'/('baseline' if args.baseline else 'reuse')
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on',
               'NETWORK=1','LINK_DEPTH=1','B_VCS=2',f'REUSE={int(not args.baseline)}','MODULE=test_network']
    if not sim('P6', work, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(key in line for key in ('latency=', 'seed=', 'TESTS=', 'fairness=', 'reuse=')):
            print(line.strip())
