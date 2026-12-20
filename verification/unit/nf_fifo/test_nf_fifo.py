import os
import random
from itertools import product

import cocotb
from cocotb.triggers import Timer
from fifo_coverage import Coverage
from fifo_scoreboard import Scoreboard


@cocotb.test()
async def fifo_regression(dut):
    width, depth = int(os.environ["WIDTH"]), int(os.environ["DEPTH"])
    mask = (1 << width) - 1
    assert len(dut.in_data) == len(dut.out_data) == width
    board = Scoreboard(depth)
    cov = Coverage(depth, width)
    dut.clk.value = 0
    half = Timer(5, units="ns")

    async def tick(data=None, ready=False, reset=False):
        valid = data is not None
        value = data & mask if valid else 0
        dut.in_valid.value = valid
        dut.in_data.value = value
        dut.out_ready.value = ready
        dut.rst_n.value = not reset
        await half
        n = len(board.model.queue)
        push, pop = board.check(dut, valid, value, ready, reset)
        cov.sample(n, valid, ready, value, reset, push, pop)
        dut.clk.value = 1
        await half
        dut.clk.value = 0
        return push

    async def drain():
        for _ in range(depth + 2):
            await tick(board.pending, True)
        assert not board.model.queue and board.pending is None

    # Exercise every request combination from every occupancy.
    for n in range(depth + 1):
        for valid, ready in product((False, True), repeat=2):
            await tick(mask, True, reset=True)
            for i in range(n):
                await tick(i)
            await tick(mask if valid else None, ready)
            await drain()
        await tick(reset=True)
        for i in range(n):
            await tick(i)
        for _ in range(16):
            await tick()
        await tick(mask, True, reset=True)
        await tick(ready=True)

    # Full-rate replacement through multiple wraps, including depth one.
    for i in range(depth):
        await tick(i)
    for i in range(8 * depth + 8):
        await tick(i + depth, True)
    for _ in range(12):
        await tick(mask)
    await drain()
    for value in [0, 0, mask, mask, mask // 3, mask ^ (mask // 3), 1]:
        await tick(value, True)
    await drain()

    if os.environ["MODE"] == "regression":
        profiles = [(0.5, 0.5), (0.9, 0.2), (0.2, 0.9), (1, 1), (0.95, 0.1)]
        trials = [(i, 5000) for i in range(10)] + [(100, 100000)]
        for seed, length in trials:
            rng = random.Random(seed)
            dut._log.info("width=%d depth=%d seed=%d cycles=%d", width, depth, seed, length)
            for i in range(length):
                if i % 32 == 0:
                    pv, pr = (rng.choice(profiles) if seed in (5, 100)
                              else profiles[seed % len(profiles)])
                data = board.pending
                if data is None and rng.random() < pv:
                    data = rng.randrange(mask + 1)
                await tick(data, rng.random() < pr, seed >= 6 and rng.random() < 0.005)
            await drain()
    cov.save(board)
