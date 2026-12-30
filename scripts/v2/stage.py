"""Build a TT overlay. Use --publish to update the P6 submission or --check to compare."""
import argparse
import json
import re
import shutil
import subprocess
import yaml
from run import ROOT, BUILD, PROFILES, TOP, RTL

parser = argparse.ArgumentParser()
parser.add_argument('profile',choices=PROFILES,default='P6',nargs='?')
action = parser.add_mutually_exclusive_group()
action.add_argument('--publish',action='store_true')
action.add_argument('--check',action='store_true')
args = parser.parse_args()
profile = args.profile
if (args.publish or args.check) and profile != 'P6':
    parser.error('The physical checkpoint uses P6')
v,d,c = PROFILES[profile]
target = BUILD/f'tt-{profile}'
src = target/'src'
src.mkdir(parents=True,exist_ok=True)
meta = yaml.safe_load((ROOT/'info.yaml').read_text())
files = ['nf_crossbar.sv','nf_v2_fifo.sv','nf_v2_rr.sv','nf_v2_config.sv','nf_v2_pmu.sv','nf_v2_router.sv',TOP+'.sv']
meta['project'].update(title='NanoFabric V2',top_module=TOP,source_files=files,clock_hz=50_000_000,
    description=('Dual-router NoC with dual-VC bidirectional links and performance counters'
                 if profile=='P6' else f'2x2 configurable NoC router with {v} VC(s) per input'))
for lane in range(2):
    for pin in range(4):
        field = 'vc' if pin == 3 else f'flit[{pin}]'
        meta['pinout'][f'ui[{4*lane+pin}]'] = f'input{lane}_{field}'
        meta['pinout'][f'uo[{4*lane+pin}]'] = f'output{lane}_{field}'
    for bit in range(2):
        meta['pinout'][f'uio[{2*lane+bit}]'] = f'lane{lane}_op[{bit}]'
    meta['pinout'][f'uio[{4+lane}]'] = f'input{lane}_accepted'
    meta['pinout'][f'uio[{6+lane}]'] = f'output{lane}_valid'
assert len(meta['pinout'])==24 and meta['project']['tiles']=='1x1'
config = json.loads((ROOT/'src/config.json').read_text())
assert config['CLOCK_PORT']=='clk' and config['CLOCK_PERIOD']==20
(target/'info.yaml').write_text(yaml.safe_dump(meta,sort_keys=False))
shutil.copyfile(ROOT/'src/config.json',src/'config.json')
# Expand the single shared declaration to remove include search dependencies.
header = (RTL/'nf_v2_config.svh').read_text().split('`define NF_V2_PARAMS')[1]
params = ' '.join(header.replace(chr(92),'').split())
for key,value in [('NUM_VCS',v),('FIFO_DEPTH',d),('CREDIT_DEPTH',c)]:
    if profile=='P6':
        assert re.search(rf'\b{key} = {value}\b',params), key
    params,n = re.subn(key+r' = \d+',f'{key} = {value}',params)
    assert n==1
for f in files:
    text = ((ROOT/'rtl' if f=='nf_crossbar.sv' else RTL)/f).read_text()
    text = text.replace('`include "nf_v2_config.svh"\n','').replace('`NF_V2_PARAMS',params)
    if profile!='P6' and f==TOP+'.sv':
        text = text.replace('NETWORK = 1','NETWORK = 0')
    (src/f).write_text(text)
if profile=='P6':
    top = (src/(TOP+'.sv')).read_text().split(') (',1)[0]
    expected = dict(NUM_INPUTS=2,NUM_OUTPUTS=2,FLIT_WIDTH=3,NUM_VCS=2,FIFO_DEPTH=1,
                    CREDIT_DEPTH=2,WEIGHT_WIDTH=2,AGE_WIDTH=3,ENABLE_WRR=1,ENABLE_QOS=1,
                    ENABLE_AGING=1,ENABLE_ADAPTIVE=1,ENABLE_CONFIG=1,ENABLE_PMU=1,ENABLE_ERROR=1,
                    ENABLE_RUNTIME_VC=1,ENABLE_QOS_MAP=1,ENABLE_DIAG=1,
                    ENABLE_CREDIT_CHECK=1,ENABLE_FIRST_FAULT=1,ENABLE_EXTENDED_PMU=1,ENABLE_WATCHDOG=1,ENABLE_WATCHDOG_SELECT=1,ENABLE_DYNAMIC_CREDIT=1,WATCHDOG_WIDTH=3,
                    CYCLE_CNT_WIDTH=8,EVENT_CNT_WIDTH=8,NUM_EVENT_CNTS=1,LINK_DEPTH=1,B_VCS=2,ENABLE_CREDIT_REUSE=1,NETWORK=1)
    assert {k:int(n) for k,n in re.findall(r'(\w+)\s*=\s*(\d+)',top)} == expected
subprocess.run(['verilator','--lint-only','-Wall','--top-module',TOP,*files],cwd=src,check=True)
subprocess.run(['yosys','-q','-p','read_verilog -sv '+' '.join(files)+
                f'; hierarchy -check -top {TOP}; proc; check -assert'],cwd=src,check=True)
print(f'{profile} V={v} FIFO={d} credits={c} staged and checked in {target}')
if args.publish or args.check:
    for rel in ['info.yaml',*('src/'+f for f in files)]:
        data = (target/rel).read_bytes()
        dest = ROOT/rel
        if args.publish and (not dest.exists() or dest.read_bytes()!=data):
            dest.write_bytes(data)
        if not dest.is_file() or dest.read_bytes()!=data:
            raise SystemExit(f'Submission mismatch: {rel}')
    print('P6 submission matches policy, PMU, clock, tile and staged RTL.')
