"""Integrated arbitration through either internal controls or actual TT GPIO."""
from collections import Counter, deque
import json
import os
import random
import cocotb
from cocotb.triggers import Timer

from link import encode
from policy_score import PolicyScore
from v2_policy import PolicyModel


@cocotb.test()
async def arbitration(dut):
    runtime = os.getenv('RUNTIME')=='1'
    errors = os.getenv('NF_ERROR')=='1'
    resources = os.getenv('NF_RES')=='on'
    credits = os.getenv('NF_CREDIT')=='on'
    if runtime:
        from config_link import ConfigLink
        link = ConfigLink(dut)
        name = 'Adaptive'
        wrr,qos,width = 1,1,2
    else:
        name = os.environ['ARB']
        wrr,qos,width = [int(os.environ[k]) for k in ('WRR','QOS','WW')]
    limit = 1<<width
    adaptive = name=='Adaptive'
    depth = int(os.environ['DEPTH'])
    age_width = 3 if runtime else len(dut.cfg_threshold)
    max_age = (1<<age_width)-1
    m = PolicyModel(wrr,qos,adaptive,depth)
    s = PolicyScore(m,limit)
    cycle = raw = 0
    weights = (1,)*4
    rr = [0,0]
    dut.clk.value = 0
    dut.ena.value = 1
    bench = {}
    pmu = None
    if os.getenv('PMU'):
        from pmu_cases import Monitor
        wide = os.environ['PMU']=='wide'
        pmu = Monitor(link,(17,18,18) if wide else (8,8,8))
    if credits:
        from credit_cases import CreditChecks
        credit = CreditChecks(link,lambda: m,s,pmu)

    async def tick(a=None,b=None,*,delay=1,reset=False,pause=False,config=None,inject=()):
        nonlocal cycle,raw,weights,m
        words = (a,b)
        if reset:
            if credits:
                credit.reset()
            if pmu:
                pmu.reset()
            if m.owner or m.used:
                s.hits['active_reset'] += 1
            s.reset(m)
            m = PolicyModel(wrr,qos,adaptive,depth)
            raw,weights = 0,(1,)*4
        elif config is not None:
            mode,new,*threshold = config
            s.hits[f'change/{raw}/{mode}'] += 1
            if m.used:
                s.hits['partial_restart'] += 1
                if pause:
                    s.hits['restart_idle'] += 1
            if m.owner and mode!=raw:
                s.hits['switch_locked'] += 1
            raw,weights = mode,new
            m.configure(raw,weights,threshold[0] if threshold else 3)
            if runtime:
                await link.write(raw,weights,m.threshold)
            s.wait.clear()
        ret = set(inject)
        for i,item in enumerate(words):
            due = [2*i+v for v in (0,1) if m.pool[2*i+v].due(cycle)]
            if item is not None and len(due)>1:
                due = [due[rr[i]]]
                rr[i] ^= 1
            ret.update(due)
        if pause:
            assert not a and not b
            ret.clear()
            if m.owner:
                s.hits['pause_locked'] += 1
        ui,op = (0x91,0) if pause else encode(words,ret)
        if not m.dual:
            ret = {bank for bank in ret if bank%2==0}
        dut.rst_n.value = int(not reset)
        dut.ui_in.value = ui
        dut.uio_in.value = op | ((cycle%16)<<4)
        if not runtime:
            dut.cfg_mode.value = raw
            dut.cfg_threshold.value = m.threshold
            dut.cfg_restart.value = int(config is not None)
            dut.cfg_weights.value = sum((x-1)<<(j*width) for j,x in enumerate(weights))
        await Timer(10,units='ns')
        heads,eligible,wins = plan = m.schedule()
        if pause or reset:
            wins = []
        offered = {(i,x[0]):x[1] for i,x in enumerate(words) if x is not None}
        arrivals = {k:w for k,w in offered.items() if not reset and (m.dual or k[1]==0) and
                    (len(m.q[k])<m.depth or k in wins)}
        flags = sum(16<<i for i,v in arrivals)
        expected = {}
        for k in wins:
            tag = heads[k]
            flags |= 64<<(tag.bank//2)
            expected[tag.bank] = tag.value
        actual = int(dut.uio_out.value)
        data = int(dut.uo_out.value)
        ctx = (cycle,raw,weights,eligible,wins)
        assert int(dut.uio_oe.value)==240 and actual==flags, ('flags',ctx,actual,flags)
        got = {2*d+((data>>(4*d+3))&1):(data>>(4*d))&7 for d in range(2)
               if actual & (64<<d)}
        assert got==expected, ('payload',ctx,got,expected)
        core = dut.router
        actual_wins = []
        for grant in (core.first,core.second):
            mask = int(grant.value)
            assert mask.bit_count()<=1, ('onehot',ctx,mask)
            if mask:
                actual_wins.append(divmod(mask.bit_length()-1,2))
        assert actual_wins==wins, ('arbitration',ctx,actual_wins)
        assert int(core.pop.value)==sum(1<<(2*i+v) for i,v in wins), ('pop',ctx)
        if not (pause or reset):
            if credits:
                credit.observe(heads)
            if runtime and ret and arrivals and wins:
                s.hits['concurrent_return'] += 1
            s.sample(raw,m,plan)
            s.observe(m,plan,arrivals,offered,ret,got)
            if pmu:
                pmu.sample(m,plan)
            lat = {k:delay.randint(1,8) if isinstance(delay,random.Random) else delay
                   for k in m.pool}
            m.advance(arrivals,wins,ret,cycle,lat)
        dut.clk.value = 1
        await Timer(10,units='ns')
        assert int(core.available.value)==sum(bool(p.free)<<k for k,p in m.pool.items()), ('tokens',ctx)
        assert int(core.cursor.value)==m.ids.index(m.order[0]), ('cursor',ctx)
        if adaptive:
            ages = sum(min(max_age,m.epoch-m.since[k])<<(j*age_width) for j,k in enumerate(m.ids))
            assert int(core.ages.value)==ages, ('age',ctx,int(core.ages.value),ages)
        dut.clk.value = 0
        cycle += 1
        return arrivals,actual_wins

    unit = (1,)*4
    heavy = (limit,)*4
    if pmu and wide:
        result = await pmu.wide(tick)
        with open('functional.json','w') as f:
            json.dump(result,f)
        return
    if adaptive:
        from adaptive_cases import exercise
        if runtime:
            await link.directed(tick,errors)
        bench.update(await exercise(tick,depth,max_age))
        if pmu:
            await pmu.exercise(tick,errors)
        if errors:
            from error_cases import exercise_errors
            bench.update(await exercise_errors(tick,link,pmu))
        if resources:
            from resource_cases import Resources
            controls = Resources(link,lambda: m,s)
            bench.update(await controls.directed(tick))
            if credits:
                bench.update(await credit.directed(tick,controls))
        if depth>1:
            # Isolate the deeper-only occupancy decision.
            with open('functional.json','w') as f:
                json.dump(dict(cycles=cycle,bench=bench),f)
            return
    else:
        await tick(reset=True)
        await tick((0,3),(0,0))
        await tick(config=(1,heavy))
        await tick(pause=True,config=(2,unit))
        await tick((1,0))
        await tick()
        await tick(reset=True)

        # Every raw mode transition, including reserved and compiled-out policies.
        for old in range(4):
            for new in range(4):
                await tick((0,0),(1,0),config=(old,heavy))
                await tick((0,0),(1,0),config=(new,unit))
        for mode in range(4):
            for v in (0,1):
                # Equal class, a single output. Measure accepted flits, not requests.
                await tick(reset=True)
                pair = ((v,0),(v,0))
                await tick(*pair,config=(mode,unit))
                counts = Counter()
                for _ in range(256):
                    _,wins = await tick(*pair)
                    counts[wins[0][0]] += 1
                assert counts[0]==counts[1]==128
                bench[f'equal/{mode}/{v}'] = [counts[0],counts[1]]
                for swap in (0,1):
                    await tick(reset=True)
                    pair = ((v,4*swap),(v,4*(1-swap)))
                    await tick(*pair,config=(mode,heavy))
                    n = s.received
                    for _ in range(128):
                        await tick(*pair)
                    assert s.received-n==256
                    bench[f'dual/{mode}/{v}/{swap}'] = s.received-n
                # Both pools reach zero on consecutive sends. The other VC progresses.
                await tick(reset=True)
                await tick((v,0),config=(mode,heavy))
                await tick((v,0),delay=6)
                await tick((v,0),(1-v,0),delay=6)
                await tick()
                for _ in range(7):
                    await tick()
            await tick(reset=True)
            await tick((0,0),(1,0),config=(mode,unit))
            counts = Counter()
            for _ in range(1024):
                _,wins = await tick((0,0),(1,0))
                counts[wins[0][1]] += 1
            assert counts[1]==(1024 if mode==2 and qos else 512)
            bench[f'mixed/{mode}'] = [counts[0],counts[1]]
            if mode==2 and qos:
                s.hits['starvation_window'] += 1
                # Stop the high source and observe low progress after the last high.
                await tick()
                _,wins = await tick()
                assert wins==[(0,0)]

        # Put both VCs at input 1 in competition for the secondary output.
        await tick(reset=True)
        await tick(None,(0,4),config=(2,unit))
        await tick(None,(0,4),delay=2)
        await tick((0,0),(0,4),delay=2)
        await tick((1,0),(1,4))
        await tick()
        if wrr:
            # Skip a missing quota holder, then flush a partial turn during pause.
            await tick(reset=True)
            await tick((0,0),config=(1,heavy))
            await tick(None,(1,0))
            await tick(None,(1,0))
            await tick(pause=True,config=(1,unit))
            await tick()
            # One earlier debit makes the first weighted winner immediately blocked.
            await tick(reset=True)
            await tick((0,0))
            await tick((0,0),delay=9)
            await tick((0,0),(1,0),config=(1,heavy),delay=9)
            await tick()
            for v in (0,1):
                for w in range(1,limit+1):
                    await tick(reset=True)
                    pair = ((v,0),(v,0))
                    await tick(*pair,config=(1,(w,w,1,1)))
                    count = [0,0]
                    rounds = 256 if name=='A4' or v==0 and w==limit else 32
                    for _ in range(rounds*(w+1)):
                        _,wins = await tick(*pair)
                        count[wins[0][0]] += 1
                    assert count==[w*rounds,rounds], (v,w,count)
                    bench[f'ratio/{v}/{w}'] = count
            # Change an active budget with both contenders still backlogged.
            await tick(reset=True)
            await tick((0,0),(1,0),config=(1,heavy))
            await tick((0,0),(1,0))
            await tick((0,0),(1,0),config=(1,unit))
            await tick((0,0),(1,0))
        if name=='A4':
            # Keep all four queues eligible. Predict replacement offers from the
            # independent model, never from a combinational DUT response.
            for ratio in (1,3):
                await tick(reset=True)
                await tick((0,0),(0,4))
                await tick((0,0),(0,4),delay=2)
                await tick((0,0),(0,4),delay=2)
                await tick((1,0),(1,4),config=(1,(ratio,1,ratio,1)))
                primary = Counter()
                total = Counter()
                for _ in range(1024):
                    _,eligible,plan = m.schedule()
                    assert len(eligible)==4 and len(plan)==2
                    vc = dict(plan)
                    _,grants = await tick((vc[0],0),(vc[1],4))
                    primary[grants[0]] += 1
                    total.update(grants)
                bench[f'four/{ratio}'] = dict(primary=[primary[k] for k in m.ids],
                                              all=[total[k] for k in m.ids])
                rounds = 1024//(1+ratio)
                assert [total[k] for k in m.ids]==[ratio*rounds,rounds]*2
                assert all(total[k]==2*primary[k] for k in m.ids)
    directed = cycle
    runs = {}
    for seed in ([11,29,47,83] if name=='A4' else [11,29]):
        rng = random.Random(seed)
        start = cycle
        await tick(reset=True)
        if adaptive:
            await tick(config=(3,unit,seed%max_age))
        if credits:
            await credit.capacity(1 if seed==11 else 2)
            await credit.arm(3 if seed==11 else 7)
        if pmu:
            await pmu.select(0,1)
            await pmu.run()
        pending = {k:deque() for k in m.ids}
        for q in pending.values():
            for _ in range(70 if name=='A4' else 16):
                n = rng.randrange(4)
                q.append(n+4*rng.randrange(2))
                q.extend(rng.randrange(8) for _ in range(n))
        for _ in range(30000):
            if pmu and _ in (50,100,150):
                await pmu.check()
                if resources:
                    await controls.snapshot()
                    await controls.qos({50:0,100:None,150:1}[_])
                if errors:
                    if credits:
                        await credit.check()
                    else:
                        await link.edge(0xa0)
                await pmu.select(*{50:(2,3),100:(4,5),150:(6,0)}[_])
            cfg = None
            if rng.random()<0.11:
                cfg = (rng.randrange(4),tuple(rng.randint(1,limit) for _ in m.ids))
                if adaptive:
                    cfg = (3 if rng.random()<0.6 else cfg[0],cfg[1],rng.randint(0,max_age))
            if rng.random()<0.04:
                await tick(pause=True,config=cfg)
                continue
            words = []
            for i in (0,1):
                live = [v for v in (0,1) if pending[i,v]]
                if live and rng.random()<0.85:
                    v = rng.choice(live)
                    words.append((v,pending[i,v][0]))
                else:
                    words.append(None)
            arrivals,_ = await tick(*words,config=cfg,delay=rng)
            for k in arrivals:
                pending[k].popleft()
            if not any(pending.values()) and not any(m.q.values()) and not any(
                    p.in_flight for p in m.pool.values()):
                s.drained()
                break
        else:
            raise AssertionError('random drain timeout')
        runs[seed] = cycle-start
        if pmu:
            await pmu.check()
            if resources:
                await controls.snapshot()
            if errors:
                if credits:
                    await credit.check()
                else:
                    await link.edge(0xa0)
    if pmu:
        if resources:
            bench['diagnostic_snapshots'] = controls.reads
        if credits:
            bench['watchdog_checks'] = credit.checks
        bench.update(pmu_checks=pmu.checks,event_deltas=[sorted(v) for v in pmu.seen])
        assert all(pmu.seen[k]==set(range(n+1)) for k,n in enumerate((2,2,1,1,1,2,2,int(errors)))), pmu.seen
    if adaptive:
        assert s.hits['switch_locked'] and s.hits['credit_stall']
        if runtime:
            assert s.hits['concurrent_return']
            bench.update(extra_management_edges=link.edges,writes=link.writes,reads=link.reads,
                         concurrent_returns=s.hits['concurrent_return'],total_edges=cycle+link.edges)
        with open('functional.json','w') as f:
            json.dump(dict(cycles=cycle,directed=directed,random=runs,bench=bench,
                           delivered=s.received,flushed=s.flushed,packets=s.complete),f)
        return
    missing = sorted(s.goals-s.hits.keys())
    with open('functional.json','w') as f:
        json.dump(dict(arb=name,width=width,wrr=wrr,qos=qos,cycles=cycle,directed=directed,
                       random=runs,accepted=s.sent,delivered=s.received,flushed=s.flushed,
                       packets=s.complete,bench=bench,goals=len(s.goals),missing=missing,
                       hits={k:s.hits[k] for k in sorted(s.goals)}),f,indent=2)
    assert not missing, missing
