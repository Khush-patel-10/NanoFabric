"""Production P6 PMU. Use --wide for the focused multi-byte GPIO check."""
import json
import sys
from run import BUILD, REPORT, TOP, sim

out = REPORT/'phase6'
out.mkdir(exist_ok=True, parents=True)
if '--synth' in sys.argv:
    from map import measure, build
    label = 'P6_pmu'
    row = measure('P6', TOP, label=label, overrides='-set ENABLE_ERROR 0', dest=out)
    net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
    assert set(net['ports']) == {'clk','rst_n','ena','ui_in','uo_out','uio_in','uio_out','uio_oe'}
    print('FF, generic comb, mapped comb, cells, area, LEF, ps:', row[7:])
else:
    wide = '--wide' in sys.argv
    name = 'wide' if wide else 'P6'
    work = BUILD/'phase6'/name
    if not sim('P6',work,options=['MODULE=test_policy','RUNTIME=1','PMU='+name]):
        raise RuntimeError(f'Check {work}/run.log')
    data = json.loads((work/'functional.json').read_text())
    print(data)
    (out/f'{name}.json').write_text(json.dumps(data,indent=2)+'\n')
