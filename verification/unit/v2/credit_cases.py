"""Receiver tokens and elapsed waiting time, independent of RTL countdowns."""
import json
import cocotb
from cocotb.triggers import Timer

from config_link import ConfigLink
from credit_model import CreditModel


class CreditChecks:
    def __init__(self,link,model,score,pmu):
        self.edge, self.model, self.score, self.pmu = link.edge,model,score,pmu
        self.checks = 0
        self.reset()

    def reset(self):
        self.score.cap = 2
        self.threshold = 0
        self.rearm()

    def rearm(self):
        self.elapsed = [0]*4
        self.mask = 0

    def observe(self,heads):
        if not self.threshold:
            return
        m = self.model()
        blocked = {f.bank for k,f in heads.items() if not m.pool[f.bank].free
                   and m.owner.get(f.bank,k)==k}
        old = self.mask
        for b in m.pool:
            self.elapsed[b] = self.elapsed[b]+1 if b in blocked else 0
            if self.elapsed[b]>=self.threshold:
                self.mask |= 1<<b
        if self.mask!=old:
            self.pmu.fault()

    async def check(self):
        await self.edge(0x84,self.threshold)
        await self.edge(0x85,self.mask)
        await self.edge(0x87,self.score.cap)
        await self.edge(0xa0,32 if self.mask else 0)
        self.checks += 1

    async def arm(self,n):
        await self.edge(0x88+n)
        self.threshold = n
        self.rearm()
        await self.check()

    async def capacity(self,n,reject=False):
        m = self.model()
        busy = bool(m.owner or any(m.q.values()) or any(p.in_flight for p in m.pool.values()))
        assert reject == (busy and n!=self.score.cap)
        await self.edge(0xa8+n-1)
        if reject:
            await self.edge(0xa0,8)
            await self.edge(0xa1)
            self.rearm()
        elif not busy:
            self.score.drained()
            self.score.cap = n
            self.score.balance = dict.fromkeys(m.pool,n)
            m.pool = {b:CreditModel(n) for b in m.pool}
        await self.check()
        await self.edge(0xb2,sum(len(p.free)<<(2*b) for b,p in m.pool.items()))

    async def directed(self,tick,controls):
        a,b = (0,0),(1,4)
        await tick(reset=True)
        await self.check()
        await self.edge(0xaa)  # unsupported capacity three
        await self.edge(0xa0,4)
        await self.edge(0xa1)
        await controls.mode(False)
        await self.capacity(1)
        await controls.mode(True)
        await controls.snapshot()
        await tick((0,1))
        await self.capacity(2,reject=True)  # buffered header
        await tick()
        await tick()
        await self.capacity(2,reject=True)  # owner only
        await tick((0,5))
        await tick()
        await self.capacity(2,reject=True)  # outstanding credit only
        await tick()
        await self.capacity(2)
        await controls.mode(False)
        await self.capacity(1)
        await tick(a)
        await tick(inject=(0,))  # full return with send cannot create a token
        await self.edge(0xa0,1)
        await self.edge(0xb2,0x54)
        await self.edge(0xa1)
        await tick()
        await controls.mode(True)
        await self.capacity(2)

        # Repeated arbitration loss with available credits is not starvation.
        await self.arm(1)
        for _ in range(10):
            await tick(a,a)
        await self.check()
        for _ in range(3):
            await tick()
        await self.capacity(1)
        # An empty owner and a competing header lack service due to ownership.
        await tick((0,1),a)
        await tick(delay=4)
        for _ in range(4):
            await tick()
        await self.check()
        await tick((0,7))
        for _ in range(5):
            await tick()

        await self.arm(3)
        await self.pmu.select(7,7)
        await self.pmu.run()
        await tick(a,b)
        await tick(a,b,delay=5)
        for _ in range(2):
            await tick()
        await self.check()  # four paused cycles must not trip either bank
        await self.check()
        await tick()
        assert self.mask==9
        await self.check()
        for _ in range(7):
            await tick()
        await self.check()  # both recovered, still sticky, no recount
        await self.pmu.check()
        assert self.pmu.values[1:]==[1,1]
        await self.edge(0x86)
        self.rearm()
        await self.check()

        # Two consecutive blocked edges including return at zero, then grant.
        await tick(a)
        await tick(a,delay=2)
        for _ in range(4):
            await tick()
        assert not self.mask
        await self.check()
        # Saturate a single bank. Rearm during the same stall and trip again.
        await self.arm(1)
        await tick(None,b)
        await tick(None,b,delay=15)
        for _ in range(10):
            await tick()
        assert self.mask==8
        await self.check()
        await self.edge(0xa1)
        self.rearm()
        await self.check()
        await tick()
        await self.check()
        await self.pmu.check()
        assert self.pmu.values[1:]==[3,3]
        await self.arm(0)
        for _ in range(6):
            await tick()
        await self.check()
        await self.pmu.check()
        await self.arm(1)
        await tick(a)
        await tick(a,delay=4)
        await tick()
        await self.check()
        await tick(reset=True)
        await self.check()
        return dict(rejected_capacity_changes=3, simultaneous_mask=9, timeout_event_edges=3)


@cocotb.test()
async def disabled(dut):
    dut.ena.value = 1
    dut.clk.value = dut.rst_n.value = 0
    dut.ui_in.value = dut.uio_in.value = 0
    await Timer(10,units='ns')
    dut.clk.value = 1
    await Timer(10,units='ns')
    dut.clk.value = 0
    link = ConfigLink(dut)
    for op in (0x84,0x85,0x86,0x87,0x88,0x8f,0xa8,0xa9):
        await link.edge(op)
        await link.edge(0xa0,4)
        await link.edge(0xa1)
    await link.edge(0xb2,0xaa)
    await link.edge(0xb0,0x0d)
    with open('functional.json','w') as f:
        json.dump(dict(unsupported=8,fixed_capacity=2),f)
