"""Focused adaptive policy checks and a single configurable P6 mapping."""
import json
import sys
import subprocess
from run import BUILD, REPORT, ROOT, RTL, TOP, sim

out = REPORT/'phase4'
out.mkdir(exist_ok=True, parents=True)
if '--synth' in sys.argv:
    from map import measure, build
    label = 'P6_A4_age3'
    row = measure('P6', TOP, label=label, defines='-DNF_V2_EVAL', overrides='-set ENABLE_PMU 0', dest=out)
    net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
    used = {b for c in net['cells'].values() for bits in c['connections'].values() for b in bits}
    for port in ('cfg_weights','cfg_restart','cfg_mode','cfg_threshold'):
        assert set(net['ports'][port]['bits']) <= used
    assert len(net['ports']['cfg_threshold']['bits']) == 3
    print('Mapped FF, generic comb, mapped comb, total, area, LEF, ps:', row[7:])
else:
    subprocess.run(['verilator','--lint-only','-Wall','-Irtl/v2','--top-module',TOP,
                    '-DNF_V2_EVAL','rtl/nf_crossbar.sv',*sorted(RTL.glob('*.sv'))],cwd=ROOT,check=True)
    profile = 'P3' if '--buffered' in sys.argv else 'P6'
    work = BUILD/'phase4'/profile
    if not sim(profile, work, options=['MODULE=test_policy','ARB=Adaptive','WW=2','WRR=1','QOS=1']):
        raise RuntimeError(f'Check {work}/run.log')
    result = json.loads((work/'functional.json').read_text())
    print(result)
    (out/f'{profile}.json').write_text(json.dumps(result,indent=2)+'\n')
