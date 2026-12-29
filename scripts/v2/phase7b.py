"""P6 runtime control checks and production wrapper map."""
import json
import sys
from run import BUILD, REPORT, TOP, sim

out = REPORT/'phase7b'
out.mkdir(exist_ok=True, parents=True)
if '--synth' in sys.argv:
    from map import measure, build
    label = 'P6_resources'
    row = measure('P6', TOP, label=label, dest=out,
                  overrides='-set ENABLE_WATCHDOG 0 -set ENABLE_DYNAMIC_CREDIT 0')
    net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
    assert set(net['ports']) == {'clk','rst_n','ena','ui_in','uo_out','uio_in','uio_out','uio_oe'}
    print('FF, generic comb, mapped comb, cells, area, LEF, ps:', row[7:])
else:
    off = '--off' in sys.argv
    name = 'disabled' if off else 'P6'
    work = BUILD/'phase7b'/name
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1',
               'NF_RES='+('off' if off else 'on'),
               'MODULE='+('resource_cases' if off else 'test_policy')]
    if not sim('P6',work,options=options):
        raise RuntimeError(f'Check {work}/run.log')
    data = json.loads((work/'functional.json').read_text())
    print(data)
    (out/f'{name}.json').write_text(json.dumps(data,indent=2)+'\n')
