"""Phase 3 runs never overwrite the published Phase 2 results."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import json
import subprocess
from run import ROOT, BUILD, REPORT, RTL, TOP, sim, collect

WORK = BUILD/'phase3'
OUT = REPORT/'phase3'
# WRR, QoS, width. Width is immaterial when WRR is disabled.
ARBS = {'A0':(0,0,2), 'A1':(1,0,2), 'A2':(0,1,2),
        **{f'A{w+2}':(1,1,w) for w in range(1,5)}}


def options(name):
    wrr,qos,width = ARBS[name]
    return ['MODULE=test_policy',f'ARB={name}',f'WW={width}',f'WRR={wrr}',f'QOS={qos}']


def verify(name):
    w = WORK/name
    flags = []
    if name != 'P6':
        wrr,qos,width = ARBS[name]
        flags = ['-DNF_V2_EVAL',"-GENABLE_ADAPTIVE=1'b0",f'-GWEIGHT_WIDTH={width}',
                 f"-GENABLE_WRR=1'b{wrr}",f"-GENABLE_QOS=1'b{qos}"]
    subprocess.run(['verilator','--lint-only','-Wall','-Irtl/v2','--top-module',TOP,
                    *flags,'rtl/nf_crossbar.sv',*sorted(RTL.glob('*.sv'))],cwd=ROOT,check=True)
    if not sim('P6',w,options=options(name) if flags else []):
        raise RuntimeError(f'Check {w}/run.log')
    collect('P6',w,OUT,name)


def synth(profiles):
    from map import measure,build
    dest = OUT/'mapping'
    dest.mkdir(parents=True,exist_ok=True)
    rows = []
    configs = dict(ARBS, Fixed=(1,1,2))
    for label in profiles:
        wrr,qos,width = configs[label]
        mode = '' if label=='Fixed' else '-DNF_V2_EVAL'
        opts = f'-set WEIGHT_WIDTH {width} -set ENABLE_WRR {wrr} -set ENABLE_QOS {qos} -set ENABLE_ADAPTIVE 0 -set ENABLE_CONFIG 0 -set ENABLE_PMU 0'
        result = measure('P6',TOP,label=label,defines=mode,overrides=opts,dest=dest)
        ff,generic,comb,count,area,lef,delay = result[7:]
        # Cursor encoding is chosen by Yosys. Check actual configuration
        # fan-in rather than predicting the synthesized state count.
        net = json.loads((build/f'{label}_{TOP}.json').read_text())['modules'][TOP]
        used = {bit for cell in net['cells'].values() for signals in cell['connections'].values()
                for bit in signals}
        for port,live in [('cfg_weights',wrr),('cfg_restart',wrr),('cfg_mode',wrr or qos)]:
            if mode:
                assert all((b in used)==bool(live) for b in net['ports'][port]['bits']), (label,port)
            else:
                assert port not in net['ports']
        rows.append([label,wrr,qos,width if wrr else '-',ff,generic,comb,count,
                     area,lef,round(area-4675.2552,4),round(area-4196.5938,4),delay])
    # Keep the earlier sweep intact when measuring only the development profile.
    report = 'synthesis.csv' if set(profiles)==set(configs) else 'synthesis_selected.csv'
    with (OUT/report).open('w') as f:
        csv.writer(f,lineterminator='\n').writerows([
            'profile enable_wrr enable_qos width ff generic_comb mapped_comb cells liberty_um2 lef_um2 delta_p6_um2 delta_v1_um2 abc_ps'.split(),
            *rows])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--synth',action='store_true')
    parser.add_argument('profiles',nargs='*')
    args=parser.parse_args()
    if args.synth:
        synth(args.profiles or ['A4'])
    else:
        with ThreadPoolExecutor(max_workers=3) as jobs:
            list(jobs.map(verify,args.profiles or ['P6','A4']))
