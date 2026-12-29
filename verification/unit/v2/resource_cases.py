"""P6 management and live state readback through TT pins."""
import json
import cocotb
from cocotb.triggers import Timer
from config_link import ConfigLink


class Resources:
    def __init__(self,link,model,score):
        self.edge = link.edge
        self.model = model
        self.score = score
        self.reads = 0

    def idle(self):
        m = self.model()
        return not (m.owner or any(m.q.values()) or any(p.in_flight for p in m.pool.values()))

    async def snapshot(self):
        m = self.model()
        priority = {None:0,0:1,1:2}[m.high_vc]
        await self.edge(0xb0,int(m.dual) | priority<<1 | int(self.idle())<<3)
        await self.edge(0xb1,sum(1<<q for q,k in enumerate(m.ids) if m.q[k]))
        await self.edge(0xb2,sum(len(p.free)<<(2*b) for b,p in m.pool.items()))
        owners = 0
        for bank,k in m.owner.items():
            q = m.ids.index(k)
            owners |= (1 | (bank//2)<<4)<<q
        await self.edge(0xb3,owners)
        self.reads += 1

    async def qos(self,high):
        await self.edge({None:0xbc,0:0xbd,1:0xbe}[high])
        self.model().high_vc = high
        self.score.wait.clear()
        await self.snapshot()

    async def mode(self,dual,*,reject=False):
        m = self.model()
        assert reject == (dual!=m.dual and not self.idle())
        await self.edge(0xb8+int(dual))
        if not reject:
            m.dual = dual
        await self.snapshot()
        await self.edge(0xa0,8 if reject else 0)
        if reject:
            await self.edge(0xa1)

    async def directed(self,tick):
        await tick(reset=True)
        await self.snapshot()
        await tick((1,5))  # queued non-final header
        await self.mode(False,reject=True)
        await tick()
        await tick()       # credit restored, empty queue, bank still owned
        assert self.model().owner and not any(p.in_flight for p in self.model().pool.values())
        await self.mode(False,reject=True)
        await self.qos(0)
        await tick((1,7))
        await tick()       # final flit sent, now only debt prevents switching
        assert not self.model().owner and not any(self.model().q.values())
        await self.mode(False,reject=True)
        await tick()
        await self.mode(False)

        # Disabled tags cannot enter queues or debit credits. A simultaneous
        # valid VC0 return is independent of the illegal VC1 offer.
        assert not (await tick((1,0),(1,4)))[0]
        await self.edge(0xa0,8)
        await self.edge(0xa1)
        await tick((0,0),(0,4))
        await self.mode(True,reject=True)
        await tick()
        await self.mode(True,reject=True)
        assert not (await tick((1,0),(1,4)))[0]
        assert self.idle()
        await self.edge(0xa0,8)
        await self.edge(0xa1)
        await tick(inject=(1,3))
        await self.edge(0xa0,8)
        await self.edge(0xa1)
        await self.mode(True)
        await tick((1,0),(1,4))
        await tick()
        await tick()
        await self.mode(False)
        await tick(reset=True)
        await self.snapshot()

        # Remap continuously competing queues without interrupting service.
        await tick((0,0),(1,0),config=(2,(1,)*4,3))
        splits = {}
        for high in (1,0,None):
            await self.qos(high)
            n = [0,0]
            for _ in range(32):
                _,wins = await tick((0,0),(1,0))
                n[wins[0][1]] += 1
            assert n=={1:[0,32],0:[32,0],None:[16,16]}[high], n
            splits[str(high)] = n
        await self.edge(0xa0)

        # All four heads present. Both stages must honor the preferred class.
        for high in (0,1):
            await tick(reset=True)
            await tick((0,0),(0,4),config=(2,(1,)*4,3))
            await tick((0,0),(0,4),delay=2)
            await tick((0,0),(0,4),delay=2)
            await tick((1,0),(1,4))
            assert all(self.model().q.values())
            await self.qos(high)
            _,wins = await tick()
            assert len(wins)==2 and all(v==high for i,v in wins)
            await self.snapshot()
            await self.edge(0xa0)
        return dict(qos_vc0_vc1=splits,busy_rejections=5)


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
    for command in (0xb0,0xb1,0xb2,0xb3,0xb8,0xb9,0xbc,0xbd,0xbe):
        await link.edge(command)
        await link.edge(0xa0,4)
        await link.edge(0xa1)
    await link.write(2,(1,)*4,3)
    dut.ui_in.value = 0x80
    dut.uio_in.value = 5
    for flags in (0x30,0x60):
        await Timer(10,units='ns')
        assert int(dut.uio_out.value)==flags
        if flags==0x60:
            assert int(dut.uo_out.value)==8
        dut.clk.value = 1
        await Timer(10,units='ns')
        dut.clk.value = 0
    await link.edge(0xa0)
    with open('functional.json','w') as f:
        json.dump(dict(unsupported_commands=9,dual_vc=True,vc1_high=True),f)
