"""Production P6 error monitoring and one single-VC invalid-tag test."""
import json
import sys
from run import BUILD, REPORT, TOP, sim

out = REPORT/'phase7a'
out.mkdir(exist_ok=True, parents=True)
if '--synth' in sys.argv:
    from map import measure, build
    label = 'P6_errors'
    row = measure('P6', TOP, label=label, dest=out,
                  overrides='-set ENABLE_RUNTIME_VC 0 -set ENABLE_QOS_MAP 0 -set ENABLE_DIAG 0')
    net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
    assert set(net['ports']) == {'clk','rst_n','ena','ui_in','uo_out','uio_in','uio_out','uio_oe'}
    print('FF, generic comb, mapped comb, cells, area, LEF, ps:', row[7:])
else:
    single = '--single' in sys.argv
    name = 'single' if single else 'P6'
    work = BUILD/'phase7a'/name
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1',
               'MODULE='+('error_cases' if single else 'test_policy')]
    if not sim('P0' if single else 'P6',work,options=options):
        raise RuntimeError(f'Check {work}/run.log')
    data = json.loads((work/'functional.json').read_text())
    print(data)
    (out/f'{name}.json').write_text(json.dumps(data,indent=2)+'\n')
