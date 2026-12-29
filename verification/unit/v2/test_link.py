"""Replay link.md through the pins and check combinational decode exhaustively."""
import os
import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def symbols(dut):
    vcs = int(os.environ['VCS'])
    assert os.environ['PROFILE'] in ('P0','P2')
    dut.clk.value = 0
    dut.ena.value = 1
    # UI, operation nibble, UO, response nibble. First edge resets both.
    trace = [(0,0,0,0)]
    if vcs==2:
        trace += [(0x41,5,0,3),(0x5a,5,0x41,15),(0x16,2,10,5),(0x7b,7,0x56,15),
                  (0x11,0,11,4),(12,3,0x70,9),(0xc6,0,0,0),(0x91,0,0,0),
                  (0,0,12,4),(0x12,0,0,0)]
    else:
        trace += [(0,1,0,1),(0,1,0,5),(0,2,0,0),(0,1,0,5),(8,1,0,0),(0,0,0,0)]
    for j,(ui,op,data,flags) in enumerate(trace):
        dut.rst_n.value = int(j!=0 and not (vcs==1 and j==6))
        dut.ui_in.value = ui
        dut.uio_in.value = op
        await Timer(10, units='ns')
        assert (int(dut.uo_out.value), int(dut.uio_out.value)) == (data,flags*16),j
        dut.clk.value = 1
        await Timer(10, units='ns')
        dut.clk.value = 0

    # No clock edges here. Inspect the wrapper/core boundary, including the
    # raw return wires that the core ignores during a management pause.
    dut.rst_n.value = 1
    core = dut.router
    for code in range(4096):
        ui,ops = divmod(code,16)
        dut.ui_in.value = ui
        dut.uio_in.value = ops
        await Timer(1, units='ns')
        pause = ops==0 and ui>=64
        assert int(core.pause.value)==pause
        returns = valid = tags = data = 0
        for i in range(2):
            op = (ops//(4**i))%4
            n = (ui//(16**i))%16
            mask = [n if n<4 else 0,0,1,2][op]
            returns |= (mask % (2**vcs)) << (i*vcs)
            valid |= int(op!=0)<<i
            tags |= (n//8)<<i
            data |= (n%8)<<(3*i)
        assert int(core.returns.value)==returns,code
        assert int(core.in_valid.value)==valid and int(core.in_vc.value)==tags,code
        assert int(core.in_data.value)==data,code
        assert int(dut.uio_oe.value)==240
