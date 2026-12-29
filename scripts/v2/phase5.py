"""P6 through the production pin interface, without NF_V2_EVAL."""
import json
import sys
from run import BUILD, REPORT, TOP, sim


def check_controls(net):
    """Verify hardware connectivity beyond the readback multiplexer."""
    signals = net['netnames']
    targets = {bit for name in ('router.ages','router.weighted.left','router.cursor')
               for bit in signals[name]['bits']}
    drivers = {}
    pending = []
    for cell in net['cells'].values():
        pins = cell['connections']
        if cell['type'].startswith('sg13g2_df'):
            if targets.intersection(pins['Q']):
                pending.extend(pins['D'])
            continue
        dirs = cell['port_directions']
        inputs = [b for p,bits in pins.items() if dirs[p]=='input' for b in bits]
        for port,bits in pins.items():
            if dirs[port]=='output':
                drivers.update(dict.fromkeys(bits,inputs))
    seen = set()
    while pending:
        bit = pending.pop()
        if bit not in seen:
            seen.add(bit)
            pending.extend(drivers.get(bit,[]))
    for name in ('cfg_mode','cfg_weights','cfg_threshold'):
        assert set(signals[name]['bits']) <= seen, name


out = REPORT/'phase5'
out.mkdir(exist_ok=True, parents=True)
if '--synth' in sys.argv:
    from map import measure, build
    label = 'P6_runtime'
    row = measure('P6', TOP, label=label, overrides='-set ENABLE_PMU 0', dest=out)
    net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
    assert set(net['ports']) == {'clk','rst_n','ena','ui_in','uo_out','uio_in','uio_out','uio_oe'}
    check_controls(net)
    print('Mapped FF, generic comb, mapped comb, total, area, LEF, ps:',row[7:])
else:
    work = BUILD/'phase5'
    if not sim('P6',work,options=['MODULE=test_policy','RUNTIME=1']):
        raise RuntimeError(f'Check {work}/run.log')
    data = json.loads((work/'functional.json').read_text())
    print(data)
    (out/'P6.json').write_text(json.dumps(data,indent=2)+'\n')
