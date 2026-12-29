"""Run from repository root. Keep all generated and archived V2 files isolated."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT/'build/v2'
REPORT = ROOT/'reports/v2'
RTL = ROOT/'rtl/v2'
TOP = 'tt_um_nanofabric_v2'
PROFILES = dict(enumerate([(1,1,1),(1,2,2),(2,1,1),(2,2,2),
                           (2,3,3),(2,4,4),(2,1,2),(2,8,8)]))
PROFILES = {f'P{i}':p for i,p in PROFILES.items()}


def sim(profile, work, rtl=RTL, link=False, options=()):
    v,d,c = PROFILES[profile]
    work.mkdir(parents=True,exist_ok=True)
    cmd = ['make','-f',str(ROOT/'verification/unit/v2/Makefile'), 'sim',
           f'PROFILE={profile}',f'ROOT={ROOT}',f'RTL={rtl}',f'VCS={v}',f'DEPTH={d}',
           f'CREDITS={c}',f'MUTANT={int(rtl!=RTL)}',*options]
    if link:
        cmd.extend(['MODULE=test_link',f'SIM_BUILD={BUILD/profile}/sim_build'])
    for name in ('results.xml','functional.json','coverage.dat'):
        (work/name).unlink(missing_ok=True)
    with (work/'run.log').open('w') as log:
        p = subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT,
                           env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
    xml = work/'results.xml'
    cases = ET.parse(xml).findall('.//testcase') if xml.exists() else []
    if len(cases)!=1 or cases[0].find('skipped') is not None:
        raise RuntimeError(f'Invalid run, inspect {work}/run.log')
    return not p.returncode and len(cases[0])==0


def collect(profile, work=None, report=REPORT, label=None):
    work = work or BUILD/profile
    cases = ET.parse(work/'results.xml').findall('.//testcase')
    assert len(cases)==1 and not len(cases[0])
    data = json.loads((work/'functional.json').read_text())
    assert not data['missing']
    total, hits, missed = Counter(), Counter(), []
    for line in (work/'coverage.dat').read_text().splitlines():
        if not line.startswith("C '"):
            continue
        meta,value = line[3:].rsplit("' ",1)
        fields = dict(p.split("\x02",1) for p in meta.split("\x01") if p)
        kind = fields['page'].split('/')[0]
        total[kind] += 1
        hits[kind] += int(value)>0
        if not int(value):
            missed.append([kind,Path(fields['f']).name,fields['l'],fields['o']])
    assert all(total[k] for k in ('v_line','v_branch','v_toggle'))
    data.update(profile=PROFILES[profile],code={k:[hits[k],total[k]] for k in total},
                misses=missed)
    report.mkdir(parents=True,exist_ok=True)
    (report/((label or profile)+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    print(label or profile, data['cycles'],data['goals'],data['code'],flush=True)


def regression(profile):
    work = BUILD/profile
    v,d,c = PROFILES[profile]
    subprocess.run(['verilator','--lint-only','-Wall','-Irtl/v2','--top-module',TOP,
                    f'-GNUM_VCS={v}',f'-GFIFO_DEPTH={d}',f'-GCREDIT_DEPTH={c}',
                    'rtl/nf_crossbar.sv',*sorted(RTL.glob('*.sv'))],cwd=ROOT,check=True)
    if not sim(profile,work):
        raise RuntimeError(f'Failed {work}/run.log')
    collect(profile)
    if profile in ('P0','P2'):
        check_link(profile)


def check_link(profile):
    work = BUILD/(profile+'-link')
    if not sim(profile,work,link=True):
        raise RuntimeError(f'Failed {work}/run.log')
    print(profile,'pin trace and 4096 decoder patterns passed',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('profiles',nargs='*',default=['P6'])
    parser.add_argument('--collect',action='store_true')
    parser.add_argument('--link-only',action='store_true')
    args=parser.parse_args()
    with ThreadPoolExecutor(max_workers=3) as jobs:
        action = check_link if args.link_only else collect if args.collect else regression
        list(jobs.map(action,args.profiles))
