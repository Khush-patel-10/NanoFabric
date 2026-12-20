import json
import random
from collections import deque
import cocotb
from cocotb.triggers import Timer
from router_model import RouterModel
from router_scoreboard import Scoreboard


def pack(bits):
    return int(bits[0]) | int(bits[1]) << 1


@cocotb.test()
async def end_to_end(dut):
    wrapper = hasattr(dut, "ui_in")
    core = dut.router if wrapper else dut
    m, sb = RouterModel(), Scoreboard()
    half = Timer(5, units="ns")
    dut.clk.value = 0

    async def tick(words=(None, None), delays=(1, 1), reset=False):
        nonlocal m
        c = sb.cycles
        valid = pack([w is not None for w in words])
        inp = (words[0] or 0) | ((words[1] or 0) << 4)
        ret = [p.due(c) for p in m.pool]
        dut.rst_n.value = not reset
        if wrapper:
            dut.ena.value = int(c != 0)
            dut.ui_in.value = inp
            dut.uio_in.value = valid | pack(ret) << 2 | ((c & 15) << 4)
        else:
            dut.in_flit.value = inp
            dut.in_valid.value = valid
            dut.credit_return.value = pack(ret)
        await half
        req, sel, tx, ready = plan = m.predict()
        if reset:
            ready, tx = [False]*2, [None]*2
        expected = pack(ready) | pack([i is not None for i in tx]) << 2
        if wrapper:
            assert int(dut.uio_oe.value) == 0xf0
            assert int(dut.uio_out.value) == expected << 4, (c, words, tx, ready)
            data = int(dut.uo_out.value)
        else:
            assert int(dut.in_ready.value) | int(dut.out_valid.value) << 2 == expected, (c, words, tx, ready)
            data = int(dut.out_flit.value)
        assert int(core.pop.value) == pack([i in tx for i in range(2)]), ("pop", c, tx)
        if reset:
            assert data == 0
            sb.reset(m)
            m = RouterModel()
        else:
            sb.check(m, plan, words, ret, data)
            m.advance(words, ready, tx, ret, c, delays)
        dut.clk.value = 1
        await half
        assert int(core.available.value) == (0 if reset else pack([bool(p.free) for p in m.pool])), ("credit", c, sb.balance)
        dut.clk.value = 0
        sb.cycles += 1
        return ready

    max_delay = 12

    async def stream(streams, rng=None, limit=None):
        queues = [deque(q) for q in streams]
        held = [None, None]
        budget = limit or (sum(map(len, streams))+10)*40
        for _ in range(budget):
            for i in range(2):
                if held[i] is None and queues[i] and (not rng or rng.random() < .78):
                    held[i] = queues[i].popleft()
            delays = [rng.randint(1, max_delay) for _ in range(2)] if rng else [1, 1]
            ready = await tick(held, delays)
            for i in range(2):
                if ready[i]:
                    held[i] = None
            if not any(queues) and held == [None, None] and not any(m.q) and not any(p.in_flight for p in m.pool):
                assert not any(m.building) and not any(r.partial for r in sb.rx)
                assert not any(sb.pending) and sb.balance == [2, 2]
                await tick()
                return
        assert limit, "drain timeout"

    await tick(reset=True)
    await tick()
    for d in range(2):
        await tick(reset=True)
        # A locked input goes empty while its rival waits with a complete header.
        await tick([8*d+3, 8*d])
        await tick([None, 8*d])
        for _ in range(6):
            await tick()
        await stream([[15, 0, 9], []])
        # Full FIFOs, locked output, no credit. Reset discards all obligations.
        await tick(reset=True)
        for j in range(5):
            await tick([8*d+7 if not j else 1, 8*d+7], [20,20])
        await tick([1, 8*d+7], reset=True)
        # Continuous contention, including a full-length packet vs header only.
        await stream([([8*d+7]+list(range(7)))*32, [8*d]*32])
        assert sb.history[d] == [0,1]*32

    for swap in range(2):
        streams = [[], []]
        for length in range(8):
            for i in range(2):
                streams[i].extend([8*(i ^ swap)+length] + [15-j for j in range(length)])
        await stream(streams)

    # Independent progress with one starved owner and one saturated output.
    for stalled in range(2):
        await tick(reset=True)
        await tick([3, 11])
        for n in range(3):
            words = [n, n]
            words[stalled] = None
            await tick(words)
        await stream([[1, 2, 3] if i == stalled else [] for i in range(2)])
        await tick(reset=True)
        for j in range(4):
            await tick([3,11] if j == 0 else [j, 15-j],
                       [12 if i == stalled else 1 for i in range(2)])
        await stream([[], []])

    # Simultaneous credit exhaustion and return, then flush both locks.
    for flush in (False, True):
        await tick(reset=True)
        for j in range(4):
            await tick([11,3] if j == 0 else [j, 15-j], [5,5])
        if flush:
            await tick(reset=True)
        else:
            await stream([[], []])
    # Identical flits and alternating destinations, including simultaneous completions.
    await stream([[0,8,0,8]*8, [8,0,8,0]*8])
    seeds = list(range(24))
    for seed in seeds:
        rng = random.Random(seed)
        max_delay = (1, 4, 12, 32)[seed % 4]
        dut._log.info("seed=%d", seed)
        await tick(reset=True)
        streams = [[], []]
        for i in range(2):
            for _ in range(250):
                header = rng.randrange(16)
                streams[i].extend([header] + [rng.randrange(16) for _ in range(header % 8)])
        if seed % 2:
            await stream(streams, rng, rng.randint(100, 500))
            await tick(reset=True)
        await stream(streams, rng)
    assert sb.sent == sb.received + sb.flushed
    assert set(sb.hits) == sb.goals, sb.goals - sb.hits.keys()
    with open("functional.json", "w") as f:
        json.dump(dict(cycles=sb.cycles, accepted=sb.sent, outputs=sb.received,
                       flushed=sb.flushed, packets=sb.completed, seeds=seeds,
                       bins=len(sb.goals), hits=sb.hits), f, indent=2)
