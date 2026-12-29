"""Elaboration guards and link encoding checks. No simulation or mapping."""
import itertools
import subprocess
import sys
from run import ROOT, TOP
sys.path.insert(0,str(ROOT/'verification/unit/v2'))
from link import check_space

for n in (1,2):
    print('link',n,check_space(n))
depths = (1,2,3,4,8)
valid = [dict(NUM_VCS=v,FIFO_DEPTH=d,CREDIT_DEPTH=c) for v,d,c in
         itertools.product((1,2),depths,depths)]
bad = [dict(NUM_VCS=3),dict(FIFO_DEPTH=5),dict(CREDIT_DEPTH=6),
       dict(WEIGHT_WIDTH=0),dict(WEIGHT_WIDTH=5),
       dict(FLIT_WIDTH=4),dict(NUM_INPUTS=3),dict(NUM_OUTPUTS=3)]
for params in valid+bad:
    overrides = ' '.join(f'-set {key} {value}' for key,value in params.items())
    flow = ('read_verilog -sv -DNF_V2_EVAL -Irtl/v2 rtl/nf_crossbar.sv rtl/v2/*.sv; '
            f'chparam {overrides} {TOP}; hierarchy -check -top {TOP}')
    p = subprocess.run(['yosys','-q','-p',flow],cwd=ROOT,text=True,capture_output=True)
    if params in valid:
        assert not p.returncode,(params,p.stderr)
    else:
        assert p.returncode and '$fatal' in p.stderr,(params,p.stderr)
print('Elaborated',len(valid),'legal profiles, rejected',len(bad),'invalid examples')
