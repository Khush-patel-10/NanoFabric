"""P6 management driver. All configuration and readback use TT pins."""
from cocotb.triggers import Timer


class ConfigLink:
    def __init__(self,dut):
        self.dut = dut
        self.edges = self.writes = self.reads = 0

    async def edge(self,command,expected=0):
        d = self.dut
        d.rst_n.value = 1
        d.ui_in.value = command
        d.uio_in.value = 0
        await Timer(10,units='ns')
        assert int(d.uio_oe.value)==0xf0 and int(d.uio_out.value)==0, ('management transfer',command)
        assert int(d.uo_out.value)==expected, ('readback',hex(command),expected,d.uo_out.value)
        d.clk.value = 1
        await Timer(10,units='ns')
        d.clk.value = 0
        self.edges += 1
        self.reads += int(command>>6==2)

    async def check(self,control,packed):
        await self.edge(0x80,control)
        await self.edge(0x81,packed)
        await self.edge(0x82)

    async def write(self,mode,weights,threshold):
        packed = sum((w-1)<<(2*i) for i,w in enumerate(weights))
        control = (threshold<<2)|mode
        await self.edge(0x40|(packed&15))
        await self.edge(0x50|(packed>>4))
        await self.edge(0xc0|control)
        self.writes += 1
        # Exercise both immediate traffic and post-commit reads.
        if self.writes%2:
            await self.check(control,packed)

    async def directed(self,tick,errors=False):
        await tick(reset=True)
        await self.check(0,0)
        await tick(config=(1,(2,3,4,1),5))
        await self.check(0x15,0x39)
        # Missing, reordered, extra or interrupted words and invalid threshold.
        for seq in [(0xc3,), (0x41,0xc2), (0x52,0xc1), (0x41,0x62,0xc0),
                    (0x41,0x52,0x53,0xc0), (0x41,0x52,0xe3)]:
            for op in seq:
                await self.edge(op)
            await self.check(0x15,0x39)
        await self.edge(0x4f)
        await self.edge(0x5f)
        await self.edge(0x81,0x39)  # staged data invisible, read aborts
        await self.edge(0xc3)
        for addr in (3,16,32,63):
            await self.edge(0x80|addr, 6 if errors and addr==32 else 0)
        await self.check(0x15,0x39)
        await self.edge(0x4e)
        await tick((0,2),(1,4))  # normal traffic aborts partial update
        await self.edge(0x5a)
        await self.edge(0xc0)
        await self.check(0x15,0x39)
        await tick((0,7),(1,4))
        # In-flight header, queued payload, both banks owe a return.
        await tick((0,6),(1,4),config=(3,(1,4,1,4),7))
        await self.check(0x1f,0xcc)
        await tick()
        await tick()
        await self.edge(0x42)
        await self.edge(0x53)
        await tick(reset=True)
        await self.edge(0xc1)
        await self.check(0,0)
