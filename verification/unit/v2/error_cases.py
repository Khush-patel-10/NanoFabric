"""Phase 7A GPIO fault injection. Only the impossible owner state needs deposit."""
import json
import cocotb
from cocotb.triggers import Timer
from config_link import ConfigLink


async def exercise_errors(tick,link,pmu):
    edge = link.edge
    await tick(reset=True)
    await edge(0xa0)
    await pmu.select(7,7)
    await pmu.run()

    async def bad(command):
        await edge(command)
        pmu.fault()

    # Four excess returns and interrupted staging on one edge count once.
    await edge(0x45)
    await tick(inject=(0,1,2,3))
    pmu.fault()
    await edge(0xa0,3)
    await bad(0xa2)
    await edge(0xa0,7)
    await bad(0x9f)
    await edge(0xa0,7)
    await pmu.check()

    # Both interrupted writes must beat simultaneous clear, even from zero.
    await edge(0xa1)
    await edge(0x95)
    await bad(0xa1)
    await edge(0xa0,2)
    await edge(0x41)
    await bad(0xa1)
    await edge(0xa0,2)
    await edge(0xa1)
    await edge(0xa0)
    await bad(0xc1)
    await bad(0x53)
    await edge(0x41)
    await edge(0x52)
    await bad(0xe1)
    await edge(0xa0,2)
    await pmu.check()

    # Credit capacity is tested before the send. A simultaneous invalid
    # return cannot manufacture another token or damage the locked packet.
    await edge(0xa1)
    await tick((0,2))
    await tick((0,7),(0,0),inject=(0,),delay=5)
    pmu.fault()
    await edge(0xa0,1)
    await edge(0xa1)
    await tick((0,6),delay=5)
    for _ in range(10):
        await tick()
    await edge(0xa0)
    await pmu.check()
    measured = pmu.values[1:]
    assert measured==[9,9], measured
    await pmu.run(False)
    await bad(0xbf)
    await pmu.check()
    await edge(0xa0,4)
    await tick(reset=True)
    await edge(0xa0)
    await pmu.check()

    # Deposit two live packet contexts on the same output VC in an empty router.
    # Both saved destinations are zero after reset. No flit or credit is injected.
    for q in (0,2):
        # Verilator exposes the generated register by its full VPI path.
        getattr(link.dut.router,f'queue[{q}].remaining').value = 1
    await Timer(1,units='ns')
    assert int(link.dut.router.active.value)==5
    await edge(0xa1)
    await edge(0xa0,16)
    await tick(reset=True)
    await edge(0xa0)
    return dict(error_counts=measured,double_owner_detected=True)


@cocotb.test()
async def single_vc(dut):
    dut.ena.value = 1
    dut.clk.value = 0
    dut.rst_n.value = 0
    dut.ui_in.value = dut.uio_in.value = 0
    await Timer(10,units='ns')
    dut.clk.value = 1
    await Timer(10,units='ns')
    dut.clk.value = 0
    dut.rst_n.value = 1
    link = ConfigLink(dut)
    await link.edge(0xa0)
    for symbol,op in [(8,1),(8,3),(2,0)]:
        dut.ui_in.value = symbol
        dut.uio_in.value = op
        await Timer(10,units='ns')
        assert int(dut.uio_out.value)==0
        dut.clk.value = 1
        await Timer(10,units='ns')
        dut.clk.value = 0
        await link.edge(0xa0,8)
        await link.edge(0xa1)
    await link.edge(0x40)
    await link.edge(0xc2)  # no QoS class pair in this profile
    await link.edge(0xa0,4)
    await link.edge(0x80)
    with open('functional.json','w') as f:
        json.dump(dict(invalid_vc_cases=3,unsupported_qos=True),f)
