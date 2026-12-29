"""Single-site edits on disposable P2 copies. Only checker failures are kills."""
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import re
import shutil
import tempfile
from pathlib import Path
from run import ROOT, BUILD, REPORT, RTL, sim

EDITS = {
    'allocation': ('(1-I)*V+VC', '(1-I)*V+(1-VC)'),
    'release_on_gap': ('active[PEER] && dest', 'active[PEER] && valid[PEER] && dest'),
    'wrong_credit': ('returns[K]', 'returns[K^1]'),
    'duplicate_input': ('!(|first[(q/V)*V+:V])', '1\'b1'),
    'fifo_bit': ('mem[wr] <= data;', "mem[wr] <= data ^ WIDTH'(1);"),
    'length': ('remaining - 1\'b1', "remaining - LW'(2)"),
    'route': ('saved : head[q][W-1]', 'saved : ~head[q][W-1]'),
    'unfair': ("QW'((q+1)%N)", "QW'(0)"),
}


def snapshot():
    return {f:hashlib.sha256(f.read_bytes()).hexdigest() for f in
            [*RTL.glob('*.sv*'),*ROOT.glob('rtl/*.sv')]}


def mutate(name):
    old,new = EDITS[name]
    with tempfile.TemporaryDirectory(dir=BUILD,prefix=name) as tmp:
        rtl = shutil.copytree(RTL,Path(tmp)/'rtl')
        src = rtl/('nf_v2_fifo.sv' if name=='fifo_bit' else 'nf_v2_router.sv')
        original = src.read_text()
        assert original.count(old)==1
        src.write_text(original.replace(old,new))
        work = rtl.parent
        passed = sim('P2',work,rtl)
        log = (work/'run.log').read_text()
        (BUILD/(name+'.log')).write_text(log)
        evidence = re.search(r'AssertionError: (.*)',log)
        status = 'survived' if passed else 'detected' if evidence else 'invalid'
        print(name,status,flush=True)
        return [name,src.name,old,new,status,evidence[1][:220] if evidence else '']


if __name__=='__main__':
    BUILD.mkdir(exist_ok=True,parents=True)
    REPORT.mkdir(exist_ok=True,parents=True)
    before = snapshot()
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(mutate,EDITS))
    assert before == snapshot()
    with (REPORT/'mutations.csv').open('w') as f:
        csv.writer(f,lineterminator='\n').writerows([['fault','file','from','to','result','first assertion'],*rows])
    assert all(r[4]=='detected' for r in rows)
