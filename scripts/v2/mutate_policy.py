"""Temporary A4 single-fault regressions using the unmodified policy oracle."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import re
import shutil
import tempfile
from phase3 import WORK, OUT, RTL, options
from mutate import snapshot
from run import sim

EDITS = {
    'wrong_weight': ('router','if (first[q]) extra = cfg_weights[q*','if (first[q]) extra = cfg_weights[(N-1-q)*'),
    'stuck_quota': ('router',"next_left = resume_turn ? left - 1'b1","next_left = resume_turn ? left - 1'b0"),
    'carry_skipped_turn': ('router','&& first[cursor]','&& (|first)'),
    'ignore_update': ('router','!cfg_restart && (|left) && first','(|left) && first'),
    'charge_secondary': ('router','if (first[q]) extra','if (pop[q]) extra'),
    'reserved_qos': ('router',"cfg_mode == 2'b10","cfg_mode[1]"),
    'invert_class': ('rr',"2'b10","2'b01"),
    'block_low': ('rr','qos && (|high)','qos'),
    'secondary_no_qos': ('router',".requests(compatible), .qos,", ".requests(compatible), .qos(1'b0),"),
    'partner_always_reload': ('router',"after = resume_turn ? left - 1'b1 : extra","after = resume_turn ? extra : extra"),
    'partner_wrong_lane': ('router','budget[lane]','budget[!lane]'),
    'partner_no_rotation': ('router','? vc : !vc','? vc : vc'),
}


def mutate(name):
    module,old,new = EDITS[name]
    with tempfile.TemporaryDirectory(dir=WORK,prefix=name) as temp:
        work = Path(temp)
        rtl = shutil.copytree(RTL,work/'rtl')
        src = rtl/f'nf_v2_{module}.sv'
        text = src.read_text()
        assert text.count(old)==1
        src.write_text(text.replace(old,new))
        try:
            passed = sim('P6',work,rtl,options=options('A4'))
        finally:
            shutil.copyfile(work/'run.log',WORK/(name+'.log'))
        log = (work/'run.log').read_text()
        evidence = re.search(r'AssertionError: (.*)',log)
        status = 'survived' if passed else 'detected' if evidence else 'invalid'
        print(name,status,flush=True)
        return [name,src.name,old,new,status,evidence[1][:200] if evidence else '']


if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    before = snapshot()
    with ThreadPoolExecutor(max_workers=3) as jobs:
        rows = list(jobs.map(mutate,EDITS))
    assert before==snapshot()
    with (OUT/'mutations.csv').open('w') as f:
        csv.writer(f,lineterminator='\n').writerows([['fault','file','from','to','result','first assertion'],*rows])
    assert all(r[4]=='detected' for r in rows)
