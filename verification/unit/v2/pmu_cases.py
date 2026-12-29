"""Pin-level PMU checks driven by the existing packet and token models."""
from cocotb.triggers import Timer


class Monitor:
    def __init__(self,link,widths=(8,8,8)):
        self.link = link
        self.widths = widths
        self.checks = 0
        self.seen = [set() for _ in range(8)]
        self.reset()

    def reset(self):
        self.enabled = False
        self.ids = (0,0)
        self.values = [0,0,0]

    def sample(self,m,plan):
        if not self.enabled:
            return
        heads,eligible,wins = plan
        # Use the packet tags and token pools before advancing the oracle.
        events = (len(wins),sum(heads[k].last for k in wins),
                  int(len(eligible)>len(wins)),int(len(heads)>len(wins)),
                  int(any(not m.pool[f.bank].free for f in heads.values())),
                  sum(v==0 for i,v in wins),sum(v==1 for i,v in wins),0)
        self.values[0] += 1
        for j,event in enumerate(self.ids,1):
            self.values[j] += events[event]
            self.seen[event].add(events[event])

    async def select(self,a,b):
        await self.link.edge(0x95)
        await self.link.edge(0xc0 | a | b<<3)
        self.ids = (a,b)

    async def run(self,enable=True):
        await self.link.edge(0x92 if enable else 0x93)
        self.enabled = enable

    async def clear(self):
        await self.link.edge(0x94)
        self.values = [0,0,0]

    async def check(self):
        flags = sum((v >= 1<<w) << i for i,(v,w) in enumerate(zip(self.values,self.widths),1))
        await self.link.edge(0x90,flags | int(self.enabled))
        await self.link.edge(0x91,self.ids[0] | self.ids[1]<<3)
        for j,(value,width) in enumerate(zip(self.values,self.widths)):
            value %= 1<<width
            for byte in range(3):
                await self.link.edge(0x96+3*j+byte,(value>>(8*byte))&255)
        self.checks += 1

    def fault(self):
        if self.enabled:
            for i,sel in enumerate(self.ids,1):
                if sel==7:
                    self.values[i] += 1
                    self.seen[7].add(1)

    async def exercise(self,tick,errors=False):
        await tick(reset=True)
        await tick()
        await self.check()
        await self.select(0,1)
        await self.run()
        await tick((0,1),(0,4))
        await tick((0,7),(0,4))
        await self.check()  # one completion from two deliveries
        await tick(config=(3,(1,2,3,4),2))
        await tick()
        await self.check()
        await self.run(False)
        await tick((0,0),(1,4))
        await tick()
        await self.check()
        await self.clear()
        await self.check()
        await self.run()
        for v in (0,1):
            await self.select(5,6)
            await tick((v,0),(v,4))
            await tick((v,0))
            await tick()
            await self.check()
        await self.select(2,3)
        await tick((0,0),(1,0))
        await tick((0,0),(1,0))
        await tick()
        await tick()
        await self.check()
        await self.select(4,7)
        for _ in range(6):
            await tick((0,0),delay=8)
        await self.check()
        # A read aborts a selector prefix. A following payload is ignored.
        await self.link.edge(0x95)
        if errors:
            await self.link.edge(0x91,4 | (7<<3))
            self.fault()
        await self.check()
        await self.link.edge(0xff)
        if errors:
            self.fault()
        await self.check()
        await tick(reset=True)
        await self.check()
        await self.select(0,0)
        await self.run()
        for n in range(260):
            await tick((0,0),(1,4))
            if n in (127,128,255,259):
                await self.check()
        assert self.values == [260,518,518]
        await self.clear()
        await self.check()
        await tick()
        await self.check()
        await tick(reset=True)
        await self.check()

    async def wide(self,tick):
        # A constant two-flit stream reaches the third byte of all counters.
        await tick(reset=True)
        await self.select(0,1)
        await self.run()
        await tick((0,0),(0,4))
        await tick((0,0),(0,4))
        d = self.link.dut
        d.uio_in.value = 0xaa  # identical offers, one VC0 return per port
        n = 0x10123
        for _ in range(n):
            await Timer(10,units='ns')
            d.clk.value = 1
            await Timer(10,units='ns')
            d.clk.value = 0
        self.values = [n+2,2*(n+1),2*(n+1)]
        await self.run(False)
        await self.check()
        await self.check()
        await tick(reset=True)
        await self.check()
        return dict(cycle_width=17,event_width=18,frozen_values=[n+2,2*(n+1),2*(n+1)])
