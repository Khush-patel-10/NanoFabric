"""Dual-router pin-only network regression for the TT harness and Verilator."""
import os
from collections import defaultdict, deque
from random import Random

import cocotb
from cocotb.triggers import Timer

from config_link import ConfigLink
from credit_model import CreditModel
from link import encode
from v2_model import Model
from v2_policy import PolicyModel


class Network:
    def __init__(self, dut):
        self.depth = int(os.getenv('LINK_DEPTH', '2'))
        self.dut = dut
        self.link = ConfigLink(dut)
        self.edge = self.link.edge
        self.cycle = 0

    async def pins(self, words, returns, flags, outputs, reset=False):
        d = self.dut
        d.rst_n.value = int(not reset)
        ui, op = encode(words, returns)
        d.ui_in.value = ui
        d.uio_in.value = op
        await Timer(10, units='ns')
        ctx = self.cycle, words, returns
        assert int(d.uio_oe.value) == 240
        assert int(d.uio_out.value) == flags, (ctx, flags, d.uio_out.value)
        for i, symbol in outputs.items():
            start = 4*(1-i)
            assert int(d.uo_out.value.binstr[start:start+4], 2) == symbol, (ctx, outputs, d.uo_out.value)
        d.clk.value = 1
        await Timer(10, units='ns')
        d.clk.value = 0

    async def reset(self):
        self.a = PolicyModel(True, True, True)
        self.b = Model(1, 1, 2)
        self.a.slots[1,0] = self.b.slots[0,0] = self.depth
        self.a.pool[2] = CreditModel(self.depth)
        self.b.pool[0] = CreditModel(self.depth)
        self.replacements = [0,0]
        self.external = {0:self.a.pool[0], 1:self.a.pool[1], 2:self.b.pool[2]}
        self.dual = True
        self.sent = defaultdict(deque)
        self.packets = self.flits = self.contests = self.cross = 0
        self.events = [0]*7
        for _ in range(2):
            await self.pins([None, None], set(), 0, {}, True)

    async def capacity(self, size):
        await self.edge(0xa7+size)
        await self.edge(0x87, size)
        assert all(not p.in_flight for p in self.external.values())
        for bank in self.external:
            node = self.a if bank < 2 else self.b
            self.external[bank] = node.pool[bank] = CreditModel(size)

    async def policy(self, mode):
        weights = (3, 1, 2, 4)
        await self.link.write(mode, weights, 3)
        self.a.configure(mode, weights, 3)

    async def diagnostics(self):
        a, b = self.a, self.b
        slots = [(a,(0,0)), (a,(0,1)), (a,(1,0)), (b,(1,0)), (b,(0,0))]
        fifo = owner = 0
        for j,(node,k) in enumerate(slots):
            fifo |= bool(node.q[k]) << j
            for bank, src in node.owner.items():
                if k == src:
                    if j == 4:
                        fifo |= 32
                    else:
                        owner |= (1 + 16*(bank//2)) << j
        free = sum(len(p.free) << (2*k) for k,p in self.external.items())
        for bit,pool in enumerate((a.pool[2], b.pool[0]),6):
            free |= bool(pool.free) << bit
        idle = not (fifo or owner or any(p.in_flight for p in self.external.values()))
        await self.edge(0xb0, 8*idle + 4 + self.dual)
        fifo |= (len(a.pool[2].free)==2)<<6 | (len(b.pool[0].free)==2)<<7
        await self.edge(0xb1, fifo)
        await self.edge(0xb2, free)
        await self.edge(0xb3, owner)

    async def tick(self, x=None, y=None, returns=(), delay=1):
        a, b = self.a, self.b
        words = [x,y]
        ah, ae, aw = a.schedule()
        bh, be, bw = b.schedule()
        arrivals = [{}, {}]
        flags = 0
        for i,(node,wins,item) in enumerate(((a,aw,x),(b,bw,y))):
            if item is None:
                continue
            v, f = item
            k = i,v
            if v and (i or not self.dual or (not a.packet[k] and f >= 4)):
                continue
            if not node.q[k] or k in wins:
                flags |= 16 << i
                arrivals[i][k] = f
        outputs = {}
        completed = 0
        for i,(heads,wins) in enumerate(((ah,aw),(bh,bw))):
            for k in wins:
                t = heads[k]
                dst, vc = divmod(t.bank,2)
                if dst != i:
                    assert k == (i,0) and not vc
                    arrivals[dst][i,0] = t.value
                else:
                    flags |= 64 << dst
                    outputs[dst] = 8*vc+t.value
                    completed += t.last
                    assert self.sent[k,dst].popleft() == t.value
        await self.pins(words, returns, flags, outputs)
        self.packets += completed
        self.flits += len(outputs)
        self.cross += int((0,0) in arrivals[1] and (1,0) in arrivals[0])
        self.contests += int(len(be) > len(bw))
        stalled = len(ah)+len(bh) > len(aw)+len(bw)
        starved = any(not node.pool[t.bank].free for node,h in ((a,ah),(b,bh)) for t in h.values())
        vc1 = sum(s>>3 for s in outputs.values())
        for j,n in enumerate((len(outputs), completed, len(ae)+len(be)>len(aw)+len(bw),
                              stalled, starved, len(outputs)-vc1, vc1)):
            self.events[j] += n
        ret = [set(returns) & {0,1}, set(returns) & {2}]
        if (0,0) in bw:
            ret[0].add(2)
        if (1,0) in aw:
            ret[1].add(0)
        # A receive-side replacement is a simultaneous upstream send and return.
        self.replacements[0] += (0,0) in arrivals[1] and (0,0) in bw
        self.replacements[1] += (1,0) in arrivals[0] and (1,0) in aw
        for i,(node,wins) in enumerate(((a,aw),(b,bw))):
            node.advance(arrivals[i], wins, ret[i], self.cycle, dict.fromkeys(node.pool,delay))
            for k,f in arrivals[i].items():
                if k[0] == i:
                    self.sent[k,node.q[k][0].bank//2].append(f)
        assert len(a.pool[2].in_flight) == len(b.q[0,0])
        assert len(b.pool[0].in_flight) == len(a.q[1,0])
        self.cycle += 1
        return flags, outputs

    async def stream(self, pending, rng=None, mode=0):
        start = self.cycle
        times = [[],[]]
        for step in range(3000):
            if rng and step%41 == 0:
                await self.diagnostics()
                await self.policy((mode+step//41)%4)
            words, returns = [], set()
            for i in range(2):
                vcs = [v for j,v in pending if j==i and pending[i,v]]
                v = rng.choice(vcs) if rng and vcs else next(iter(vcs),None)
                words.append(None if v is None else (v,pending[i,v][0]))
                due = [k for k,p in self.external.items() if k//2==i and p.due(self.cycle)]
                returns.update(due if v is None else due[:1])
            flags, outputs = await self.tick(*words,returns,rng.randint(1,6) if rng else 1)
            for i,word in enumerate(words):
                if flags & (16<<i):
                    pending[i,word[0]].popleft()
                if i in outputs:
                    times[i].append(self.cycle-start-1)
            if not any(pending.values()) and not any(self.sent.values()) and not any(
                    p.in_flight for p in self.external.values()):
                assert all(not n.owner and not any(n.q.values()) and not any(n.packet.values())
                           for n in (self.a,self.b))
                await self.diagnostics()
                await self.edge(0xa0)
                return times
        raise AssertionError('network failed to drain')


async def directed(n):
    await n.reset()
    await n.diagnostics()
    await n.edge(0x87,2)
    await n.edge(0x95)
    await n.edge(0xc7)
    await n.edge(0x92)
    await n.tick((1,4),(1,0))
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.edge(0x9c)
    await n.edge(0xa0,4)
    await n.edge(0x99,2)
    await n.edge(0xa1)
    await n.edge(0xb8)
    n.dual = False
    await n.tick((1,0))
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.capacity(1)
    await n.diagnostics()
    await n.edge(0xb9)
    n.dual = True
    # A-local VC1 payload with bit 2 high, then a forbidden replacement header.
    await n.tick((1,1))
    await n.tick((1,7))
    await n.tick((1,4),returns={1})
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.tick()
    await n.tick(returns={1})
    await n.diagnostics()

    # Both directions in flight, one token spent each way. Pause and reject
    # changes, then leave empty reservations after forwarding only the headers.
    await n.tick((0,5),(0,1))
    await n.tick()
    await n.diagnostics()
    await n.edge(0xa9)
    await n.edge(0x87,1)
    await n.edge(0xb8)
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.tick()
    await n.tick(returns={0,2})
    await n.diagnostics()
    await n.edge(0xb8)
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.tick((0,0),(0,7))
    await n.tick()
    await n.tick()
    await n.edge(0xa9)
    await n.edge(0x87,1)
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.tick(returns={0,2})
    await n.diagnostics()
    await n.capacity(2)
    await n.tick((0,7),(0,3))
    await n.tick((0,2),(0,5))
    await n.reset()
    await n.diagnostics()

    # A full external sink holds B->A. The next B flit must wait in B.
    await n.capacity(1)
    await n.tick((0,0))
    await n.tick(y=(0,0))
    for _ in range(n.depth):
        await n.tick(y=(0,0))
    await n.diagnostics()
    flags,_ = await n.tick(y=(0,0))
    assert flags == 0
    await n.diagnostics()
    await n.stream({(1,0):deque([0])})
    # VC1 credit on B is invalid even alongside an accepted local VC0 flit.
    await n.tick(y=(0,4),returns={3})
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.stream({})
    # A local B header meets a remote header on B's external output.
    await n.reset()
    await n.tick((0,4))
    await n.tick(y=(0,4))
    await n.stream({})
    assert n.contests == 1

    # Starve both external VC0 banks, then fill the internal A->B FIFO.
    await n.capacity(1)
    await n.edge(0x8a)
    await n.tick((0,0),(0,4))
    await n.tick((0,0),(0,4))
    await n.tick()
    await n.diagnostics()
    await n.edge(0x85)
    await n.tick()
    await n.edge(0x85,5)
    await n.tick(returns={0})
    await n.tick((0,4))
    await n.tick((0,4),returns={0})
    if n.depth == 2:
        await n.tick((0,4))
    await n.tick()
    await n.diagnostics()
    await n.tick()
    await n.edge(0x85,13)
    await n.edge(0x86)
    await n.edge(0x88)
    await n.stream({})
    await n.tick((1,0))
    await n.tick((1,0))
    await n.edge(0x89)
    await n.tick()
    await n.edge(0x85,2)
    await n.edge(0x88)
    await n.stream({})


@cocotb.test()
async def network(dut):
    dut.clk.value = 0
    dut.ena.value = 1
    n = Network(dut)
    await directed(n)
    # Exhaust external slots, fill both links with distinct header/payload
    # sequences, pause while full, then recover with outstanding packets.
    await n.reset()
    await n.capacity(1)
    await n.tick((0,0),(0,4))
    await n.tick((0,7),(0,3))
    for i in range(n.depth):
        await n.tick((0,i),(0,7-i))
        await n.diagnostics()
    assert all(not pool.free for pool in (n.a.pool[2],n.b.pool[0]))
    await n.edge(0xa9)
    await n.edge(0x87,1)
    await n.edge(0xa0,8)
    await n.edge(0xa1)
    await n.diagnostics()
    await n.stream({(0,0):deque(range(n.depth,3)), (1,0):deque(7-i for i in range(n.depth,3))})

    for remote, sources in ((False,(0,1)), (True,(0,)), (True,(1,)), (True,(0,1))):
        await n.reset()
        await n.edge(0x92)
        start = n.cycle
        # 32 maximum-length packets per active source with changing payloads.
        pending = {}
        for i in sources:
            pending[i,0] = deque()
            for j in range(32):
                pending[i,0].extend((4*(i^remote)+3, j%8, 7-j%8, i))
        times = await n.stream(pending)
        latency = 1 + remote
        interval = 2 if remote and n.depth == 1 else 1
        expected = [latency+j*interval for j in range(128)]
        for i in sources:
            assert times[i^remote] == expected
        assert n.packets == 32*len(sources)
        assert n.replacements == [127 if remote and n.depth==2 and i in sources else 0
                                  for i in range(2)]
        await n.edge(0x93)
        await n.edge(0x99,n.flits%256)
        await n.edge(0x90,4*(n.flits>=256)+2*(n.cycle-start>=256))
        await n.tick()
        await n.edge(0x96,(n.cycle-start-1)%256)
        await n.edge(0x94)
        await n.edge(0x90)
        await n.edge(0x96)
        await n.edge(0x99)
        observed = times[sources[0]^remote]
        dut._log.info('depth=%d remote=%d sources=%s latency=%d clocks, %.2f total flits/clock',
                      n.depth,remote,sources,observed[0],127*len(sources)/(observed[-1]-observed[0]))
    for seed in (11,29):
        await n.reset()
        rng = Random(seed)
        await n.capacity(1 if seed == 11 else 2)
        start = n.cycle
        for event in range(7):
            await n.edge(0x95)
            await n.edge(0xc0+event)
            await n.edge(0x91,event)
            await n.edge(0x94)
            await n.edge(0x92)
            before, base = n.events[event], n.cycle
            streams = {}
            for i,v in ((0,0),(0,1),(1,0)):
                q = streams[i,v] = deque()
                for j in range(8):
                    length = j%4
                    dst = 0 if v else rng.randrange(2)
                    q.append(4*dst+length)
                    q.extend(rng.randrange(8) for _ in range(length))
            await n.stream(streams,rng,event%4)
            await n.edge(0x93)
            await n.edge(0x96,(n.cycle-base)%256)
            await n.edge(0x99,(n.events[event]-before)%256)
        assert n.packets == 168 and n.flits == 420 and n.contests and n.cross
        dut._log.info('seed=%d cycles=%d packets=%d flits=%d B contention=%d bidirectional=%d',
                      seed,n.cycle-start,n.packets,n.flits,n.contests,n.cross)
