import os
import random
from itertools import product

import cocotb
from cocotb.triggers import Timer
from crossbar_coverage import Coverage
from crossbar_scoreboard import Scoreboard


@cocotb.test()
async def crossbar_regression(dut):
    width = int(os.environ["WIDTH"])
    size = 1 << width
    mask = size-1
    board, cov = Scoreboard(width), Coverage(width)
    settle = Timer(1, units="ns")
    a_in, b_in = dut.in0_flit, dut.in1_flit
    x, y = dut.out0_sel, dut.out1_sel
    u, v = dut.out0_flit, dut.out1_flit
    assert all(len(port) == width for port in (a_in, b_in, u, v))

    async def drive(a, b, selection):
        s0, s1 = divmod(selection, 4)
        a_in.value, b_in.value = a, b
        x.value, y.value = s0, s1
        await settle
        board.check(a, b, s0, s1, (int(u.value), int(v.value)))

    legal = (0, 1, 2, 4, 6, 8, 9)
    invalid = tuple(n for n in range(16) if n not in legal)
    for code in range(16):
        for bit in range(width):
            one = 1 << bit
            for a, b in ((0,0), (one,0), (one,mask), (mask,mask), (mask ^ one,one),
                         (0,one), (mask,one), (mask,mask ^ one)):
                await drive(a, b, code)

    board.phase = "transitions"
    for prior, current in product(range(16), repeat=2):
        await drive(mask, 0, prior)
        await drive(mask, 0, current)
        cov.transitions[prior, current] += 1

    trials = [(i, 5000) for i in range(10)]
    for seed, count in trials:
        board.phase = f"random seed {seed}"
        rng = random.Random(seed)
        pool = (range(16), legal, (6,9), (0,0,0,1,2,4,8), invalid)[seed % 5]
        code = rng.choice(pool)
        a, b = rng.randrange(size), rng.randrange(size)
        for i in range(count):
            if seed != 5 or i % 32 == 0:
                code = rng.choice(pool)
            if seed != 6 or i % 32 == 0:
                a, b = rng.randrange(size), rng.randrange(size)
            await drive(a, a ^ mask if seed == 9 else b, code)

    board.phase = "exhaustive"
    for a in range(size):
        if a % 32 == 0:
            dut._log.info("width=%d exhaustive input 0 = %d/%d", width, a, mask)
        for b in range(size):
            for code in range(16):
                await drive(a, b, code)
                cov.exhaustive(a, b, code // 4, code % 4)
    cov.save(board, trials)
