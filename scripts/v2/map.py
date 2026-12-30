"""V1-compatible flattened maps. ABC stime reports only the logic between cuts."""
import csv
import re
import subprocess
from run import ROOT, BUILD, REPORT, TOP, PROFILES

rev = 'c4b8b4e5e7a05f375cca3815d51b3a37721fbf5c'
base = ROOT/'.eda/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell'
assert rev in base.resolve().parts
lib = base/'lib/sg13g2_stdcell_typ_1p20V_25C.lib'
sizes = {name:float(x)*float(y) for name,x,y in
         re.findall(r'^MACRO (\w+).*?\bSIZE ([.\d]+) BY ([.\d]+)',
                    (base/'lef/sg13g2_stdcell.lef').read_text(),re.M|re.S)}
out = REPORT/'mapping'
out.mkdir(exist_ok=True,parents=True)
build = BUILD/'mapping'
build.mkdir(exist_ok=True,parents=True)
abc = build/'map.abc'
# Yosys 0.33 default unconstrained ABC Liberty flow, followed by reporting only.
abc.write_text('strash; &get -n; &fraig -x; &put; scorr; dc2; dretime; strash; '
               '&get -n; &dch -f; &nf; &put; stime -p\n')


def measure(profile,top,*,label=None,defines='',overrides='',dest=out):
    v,d,c = PROFILES[profile]
    # Historical sweeps and reports use the standalone TT wrapper.
    if top == TOP and '-set NETWORK ' not in overrides:
        overrides += ' -set NETWORK 0'
        if '-set NUM_EVENT_CNTS ' not in overrides:
            overrides += ' -set NUM_EVENT_CNTS 2'
    if top == TOP and '-set ENABLE_EXTENDED_PMU ' not in overrides:
        overrides += ' -set ENABLE_EXTENDED_PMU 0'
    name = f'{label or profile}_{top}'
    flow = f"""
        read_liberty -lib -ignore_miss_func {lib}
        read_verilog -sv {defines} -Irtl/v2 rtl/nf_crossbar.sv rtl/v2/*.sv
        chparam -set NUM_VCS {v} -set FIFO_DEPTH {d} -set CREDIT_DEPTH {c} {overrides} {top}
        synth -nordff -flatten -top {top}
        scc -expect 0
        check -assert
        select -assert-none t:*LATCH*
        tee -o {build}/{name}.generic stat
        dfflibmap -liberty {lib}
        abc -liberty {lib} -script {abc}
        clean
        check -assert
        tee -o {build}/{name}.mapped stat -liberty {lib}
        {f'write_json {build}/{name}.json' if label else ''}
    """
    log = build/(name+'.log')
    with log.open('w') as f:
        subprocess.run(['yosys','-Q','-p',flow],cwd=ROOT,stdout=f,
                       stderr=subprocess.STDOUT,check=True)
    generic,mapped = [(build/(name+'.'+suffix)).read_text() for suffix in ('generic','mapped')]
    gn,mn = [int(re.search(r'Number of cells:\s+(\d+)',s)[1]) for s in (generic,mapped)]
    cells = {k:int(n) for k,n in re.findall(r'^\s+(sg13g2_\w+)\s+(\d+)',mapped,re.M)}
    ff = sum(n for k,n in cells.items() if k.startswith('sg13g2_df'))
    assert sum(cells.values())==mn
    assert ff == sum(map(int,re.findall(r'\$_\w*DFF\w*_\s+(\d+)',generic)))
    area = float(re.search(r'Chip area .*?:\s+([.\d]+)',mapped)[1])
    footprint = sum(sizes[k]*n for k,n in cells.items())
    text = re.sub(r'\x1b\[[0-9;]*m','',log.read_text())
    path = '\n'.join(line.rstrip() for line in text.splitlines() if line.startswith('ABC:') and
                     re.search(r'Delay\s*=|Path\s+\d+|Start-point|End-point',line))
    match = re.search(r'Delay\s*=\s*([.\d]+)\s*ps',path)
    delay = float(match[1]) if match else 'NA'
    warnings = sorted(set(re.findall('^Warning: .*',text,re.M)))
    detail = f' {label} {defines} {overrides}'.rstrip() if label else ''
    (dest/(name+'.txt')).write_text(f'{profile} {top} V={v} FIFO={d} Credit={c}{detail}\n{rev} {lib.name}\n'
        f'LEF {footprint:.4f} um^2\n'+generic+mapped+'\nABC combinational cuts only\n'+path+'\n'+'\n'.join(warnings)+'\n')
    print(name,ff,mn,area,delay,flush=True)
    return [profile,top,v,d,c,2*v*d,2*v*c,ff,gn-ff,mn-ff,mn,area,round(footprint,4),delay]


if __name__=='__main__':
    rows = [measure(p,t) for p in PROFILES for t in ('nf_v2_router',TOP)]
    with (ROOT/'reports/router/integrated.csv').open() as f:
        v1 = {r['top']:float(r['liberty_um2']) for r in csv.DictReader(f)}
    with (REPORT/'synthesis.csv').open('w') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow('profile top vcs fifo credit fifo_slots receiver_slots ff generic_comb mapped_comb cells liberty_um2 lef_um2 abc_ps delta_v1_um2 delta_p2_um2'.split())
        for r in rows:
            before = v1['tt_um_nanofabric' if r[1]==TOP else 'nanofabric_router']
            p2 = next(row[11] for row in rows if row[:2]==['P2',r[1]])
            writer.writerow(r+[round(r[11]-before,4),round(r[11]-p2,4)])
