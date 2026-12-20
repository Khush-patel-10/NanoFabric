import random

import cocotb
from cocotb.triggers import Timer
from packet_scoreboard import Scoreboard
from packet_coverage import Coverage


@cocotb.test()
async def packet_regression(dut):
    board = Scoreboard()
    coverage = Coverage()
    dut.clk.value = 0
    half = Timer(5, units="ns")

    async def tick(flit=0, valid=True, ready=True, reset=False):
        dut.rst_n.value = not reset
        dut.in_flit.value = flit
        dut.in_valid.value = valid
        dut.out_ready.value = ready
        await half
        partial = board.model.partial.copy()
        accepted = board.check(dut, flit, valid, ready, reset)
        coverage.sample(partial, flit, valid, ready, reset, bool(dut.packet_done.value))
        dut.clk.value = 1
        await half
        dut.clk.value = 0
        return accepted

    await tick(reset=True)
    await tick(valid=False)
    # Every header twice, once uninterrupted and once with gaps and stalls.
    for stalls in (False, True):
        for length in range(8):
            for dest in range(2):
                packet = [8 * dest + length] + [8 * (1 - dest) + i for i in range(length)]
                for flit in packet:
                    if stalls:
                        for i in range(4):
                            await tick(15 - i, valid=False, ready=bool(i % 2))
                        for _ in range(3):
                            await tick(flit, ready=False)
                    await tick(flit)
                assert not board.model.partial

    # Reset with every possible number of payloads still outstanding.
    for remaining in range(1, 8):
        await tick(15)
        for i in range(7 - remaining):
            await tick(i)
        await tick(4, ready=False)
        await tick(4, reset=True)
        await tick(0)
        assert not board.model.partial

    for seed in range(10):
        dut._log.info("Random packet seed %d", seed)
        rng = random.Random(seed)
        for _ in range(200):
            header = rng.randrange(16)
            packet = [header] + [rng.randrange(16) for _ in range(header % 8)]
            for flit in packet:
                while rng.random() < 0.35:
                    await tick(rng.randrange(16), valid=False, ready=rng.choice([True, False]))
                for attempt in range(64):
                    if await tick(flit, ready=rng.random() < 0.55):
                        break
                else:
                    raise AssertionError("random traffic timeout")
            assert not board.model.partial
    await tick(valid=False)
    assert board.completed == 2039 and not board.stream
    coverage.save(board)
