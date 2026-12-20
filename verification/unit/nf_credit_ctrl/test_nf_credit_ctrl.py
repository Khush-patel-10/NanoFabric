from itertools import product
import os
import random

import cocotb
from cocotb.triggers import Timer
from credit_model import CreditModel
from credit_scoreboard import Scoreboard
from credit_coverage import CreditCoverage


@cocotb.test()
async def credit_regression(dut):
    depth = int(os.environ["DEPTH"])
    model = CreditModel(depth)
    board = Scoreboard(depth)
    coverage = CreditCoverage(depth)
    assert len(dut.credit_count) == depth.bit_length()
    dut.clk.value = 0
    half, quarter = Timer(4, units="ns"), Timer(2, units="ns")

    async def tick(req=False, ret=False, reset=False, delay=1, defensive=False, probe=False):
        n = len(model.free)
        expected = model.predict(req, reset)
        dut.rst_n.value = not reset
        dut.tx_req.value = req
        if probe:
            dut.credit_return.value = not ret
            await quarter
            board.before(dut, expected, n, req, not ret, reset)
        dut.credit_return.value = ret
        await (quarter if probe else half)
        board.before(dut, expected, n, req, ret, reset)
        accepted = expected[1]
        latency = model.advance(accepted, ret, board.cycles, delay, reset, defensive)
        dut.clk.value = 1
        await half
        board.after(dut, model, n, accepted, ret, reset, defensive)
        coverage.sample(n, req, ret, reset, accepted, len(model.free), latency, defensive)
        dut.clk.value = 0
        return accepted

    # Reach each state using only completed transactions, never backdoor writes.
    for n in range(depth+1):
        for req, ret in product((False, True), repeat=2):
            await tick(reset=True)
            for _ in range(depth-n):
                await tick(True)
            assert len(model.free) == n
            await tick(req, ret, defensive=n == depth and ret, probe=True)
        await tick(reset=True)
        for _ in range(depth-n):
            await tick(True)
        await tick(True, True, reset=True, probe=True)

    # Held-high returns restore one slot per edge. Excess returns saturate.
    for _ in range(4):
        for _ in range(depth):
            await tick(True)
        for _ in range(32):
            await tick(True)
        for _ in range(depth):
            await tick(ret=True)
        for _ in range(16):
            await tick(ret=True, defensive=True)
            await tick(True, True, defensive=True)

    # Keep request high across exhaustion and a return at zero.
    await tick(reset=True)
    for _ in range(depth):
        await tick(True)
    assert not await tick(True, True)
    assert await tick(True)
    await tick(reset=True)

    # Earliest legal feedback returns the previous cycle's transmission.
    for i in range(256):
        accepted = await tick(True, model.due(board.cycles))
        assert accepted == (depth > 1 or i % 2 == 0)

    profiles = [(0.5,1,4), (1,1,1), (0.95,4,16), (1,16,64),
                (0.15,1,8), (0.9,1,16), (1,8,8)]
    trials = [(s, 5000) for s in range(10)] + [(100, 100000)]
    for seed, steps in trials:
        board.seed = seed
        dut._log.info("depth=%d seed=%d steps=%d", depth, seed, steps)
        rng = random.Random(seed)
        await tick(reset=True)
        for step in range(steps):
            if step % 32 == 0:
                prob, low, high = profiles[seed] if seed < 7 else rng.choice(profiles)
            if seed >= 8 and rng.random() < 0.004:
                await tick(True, model.due(board.cycles), reset=True)
            else:
                await tick(rng.random() < prob, model.due(board.cycles),
                           delay=rng.randint(low, high))
        while model.in_flight:
            await tick(ret=model.due(board.cycles))
        await tick()
        assert len(model.free) == depth
    coverage.save(board, trials)
