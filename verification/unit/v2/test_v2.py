"""Phase 2 wrapper regression, including a separate structural event monitor."""
from collections import deque
import json
import os
import random

import cocotb
from cocotb.triggers import Timer

from link import encode
from scoreboard import Score
from v2_model import Model


@cocotb.test()
async def router(dut):
    vcs, depth, cap = (int(os.environ[k]) for k in ('VCS','DEPTH','CREDITS'))
    full = os.environ['PROFILE'] == 'P2'
    m = Model(vcs,depth,cap)
    s = Score(m,cap)
    cycle = 0
    dut.clk.value = 0
    dut.ena.value = 1
    rr = [0,0]

    async def tick(words=(None,None), delay=1, reset=False, pause=None, inject=None):
        nonlocal m,cycle
        # Downstream can return both VCs on an idle lane, one on a busy lane.
        ret = set()
        for i,item in enumerate(words):
            due = [2*i+v for v in range(vcs) if m.pool[2*i+v].due(cycle)]
            if item is not None and len(due)>1:
                due = [due[rr[i]]]
                rr[i] ^= 1
            ret.update(due)
        if inject is not None:
            ret = set(inject)
        ui,op = encode(words,ret) if pause is None else (pause,0)
        dut.rst_n.value = int(not reset)
        dut.ui_in.value = ui
        dut.uio_in.value = op | ((cycle%16)<<4)
        await Timer(10,units='ns')
        plan = m.schedule()
        heads,eligible,wins = plan
        if reset or pause is not None:
            wins = []
        offers = {(i,x[0]):x[1] for i,x in enumerate(words) if x is not None}
        arrivals = {k:w for k,w in offers.items() if k in m.q and
                    (len(m.q[k]) < depth or k in wins) and not reset and pause is None}
        flags = sum(16<<i for i,v in arrivals)
        exp = {}
        for k in wins:
            f = heads[k]
            flags |= 64 << (f.bank//2)
            exp[f.bank] = f.value
        actual = int(dut.uio_out.value)
        data = int(dut.uo_out.value)
        ctx = (cycle,words,ret,eligible,wins)
        assert int(dut.uio_oe.value)==240 and actual == flags, ('handshake',ctx,actual,flags)
        got = {2*d+((data>>(4*d+3))&1): (data>>(4*d))&7 for d in range(2)
               if actual & (64<<d)}
        assert got == exp, ('data/tag',ctx,got,exp)
        # Observe all internal pops as well, including a possible hidden double pop.
        core = dut.router
        assert int(core.pop.value)==sum(1<<(i*vcs+v) for i,v in wins), ('pop',ctx)
        if reset:
            s.reset(m)
            m = Model(vcs,depth,cap)
        elif pause is not None:
            s.hits['pause'] += 1
        else:
            s.observe(m,plan,arrivals,offers,ret,got)
            lat = {b:delay if isinstance(delay,int) else delay.randint(1,12) for b in m.pool}
            m.advance(arrivals,wins,ret,cycle,lat)
        dut.clk.value = 1
        await Timer(10,units='ns')
        expected = sum(bool(p.free) << (b//2*vcs+b%2) for b,p in m.pool.items())
        assert int(core.available.value)==expected, ('credits',ctx,expected)
        dut.clk.value = 0
        cycle += 1
        return arrivals,got

    async def stream(streams,rng=None,delay=1):
        pending = {k:deque(streams.get(k,())) for k in m.ids}
        for _ in range(1000+40*sum(map(len,pending.values()))):
            choices = []
            for i in range(2):
                live = [v for v in range(vcs) if pending[i,v]]
                if not live or (rng and rng.random()<0.17):
                    choices.append(None)
                else:
                    v = rng.choice(live) if rng else live[0]
                    choices.append((v,pending[i,v][0]))
            accepted,_ = await tick(choices,rng or delay)
            for k in accepted:
                pending[k].popleft()
            if not any(pending.values()) and not any(m.q.values()) and not any(
                    p.in_flight for p in m.pool.values()):
                s.drained()
                return
        raise AssertionError('drain timeout')

    await tick(reset=True)
    await tick([(0,0),(0,4)])
    await tick(pause=0xc6)
    await tick(pause=0x91)
    await tick(pause=0x40)
    await tick(inject=[0,2])  # invalid returns simultaneous with full-bank sends
    await stream({})
    if vcs==1:
        await tick([(1,7),(1,0)])
    else:
        # Force both banks due together and verify the idle double-return mask.
        await tick([(0,0),None])
        await tick([(1,0),None],2)
        await tick()
        await tick()

    # Locked rival, owner gap, reset with active reservations and queued traffic.
    await tick(reset=True)
    await tick([(0,3),(0,0)])
    await tick()
    await tick()
    await tick(reset=True)
    for swap in (0,1):
        for v in range(vcs):
            streams = {}
            for i in range(2):
                streams[i,v] = []
                for n in range(4):
                    streams[i,v] += [4*(i^swap)+n] + [(7-i-j)%8 for j in range(n)]
            await stream(streams)
    # Exhaust every pool and fill every queue with long-latency returns.
    for v in range(vcs):
        await stream({(i,v):[4*i+3,1,5,6]*8 for i in range(2)},delay=24)
        await tick(reset=True)
        await stream({(0,v):[0]*16,(1,v):[0]*16})
    # Place a tail at the first exhausted slot, including when cap is eight.
    await stream({(0,0):[0]*(cap-1)+[1,6]},delay=20)

    # Matched HOL experiment. Keep VC0 blocked behind its own credit window.
    await tick(reset=True)
    for _ in range(cap+1):
        await tick([(0,0),None],delay=64)
    await tick([(vcs-1,4),None],delay=64)
    _,out = await tick(delay=64)
    hol_progress = bool(out)
    assert hol_progress == (vcs==2)
    await tick(reset=True)
    if vcs==2 and cap>1:
        for _ in range(cap+1):
            await tick([(0,0),None],delay=64)
        await tick([(1,0),None],delay=64)
        _,out = await tick(delay=64)
        assert out == {1:0}
        await tick(reset=True)
    if vcs==2:
        # Locked VC0 awaits its tail. Send VC1 on the same destination.
        await tick([(0,1),None])
        await tick([(0,5),None],delay=16)
        await tick([(1,0),None])
        await tick()
        await stream({})
        # Both heads at the same physical input become eligible.
        await tick(reset=True)
        for _ in range(cap+1):
            await tick([(0,0),None],delay=cap+1)
        await tick([(1,4),None])
        await stream({})

    # Keep two disjoint outputs busy for 128 measured edges after initial fill.
    bench = {}
    for kind in ('fixed','striped'):
        await tick(reset=True)
        seq = [0,0]
        stalls = 0
        before = s.received
        for j in range(129):
            words = [(seq[i]%vcs if kind=='striped' else 0,4*i) for i in range(2)]
            a,got = await tick(words)
            for i,v in a:
                seq[i] += 1
            if j and not got:
                stalls += 1
        tx = s.received-before
        bench[kind] = dict(flits=tx,cycles=128,credit_stall_cycles=stalls)
        assert tx == (128 if cap==1 and (kind=='fixed' or vcs==1) else 256)
        await stream({})
    directed = cycle
    runs = {}
    for seed in ([11,29,47,83,131,197,257,419] if full else [11,29]):
        rng = random.Random(seed)
        start = cycle
        await tick(reset=True)
        streams = {}
        for k in m.ids:
            words = streams[k] = []
            for _ in range(100 if full else 20):
                n = rng.randrange(4)
                words.append(n + 4*int(rng.random()<0.35))
                words.extend(rng.randrange(8) for _ in range(n))
        await stream(streams,rng)
        runs[seed] = cycle-start
    missing = sorted(s.goals-s.hits.keys())
    report = dict(cycles=cycle,directed=directed,random=runs,accepted=s.sent,delivered=s.received,
                  flushed=s.flushed,packets=s.complete,max_losses=s.max_wait,bench=bench,
                  hol_progress=hol_progress,goals=len(s.goals),missing=missing,hits=s.hits)
    with open('functional.json','w') as file:
        json.dump(report,file,indent=2)
    assert not missing,missing
