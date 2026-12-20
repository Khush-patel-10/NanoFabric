"""Tiny Tapeout pin-level regression; no DUT hierarchy is inspected."""
from collections import deque
import random

import cocotb
from cocotb.triggers import Timer

from router_model import RouterModel
from router_scoreboard import Scoreboard


def pair(a, b):
    return int(bool(a)) | (int(bool(b)) << 1)


def packet(dest, payload):
    return [(dest << 3) | len(payload), *payload]


@cocotb.test()
async def nanofabric_pin_level(dut):
    model = RouterModel()
    score = Scoreboard()
    cycle = 0
    dut.clk.value = 0
    dut.rst_n.value = 0
    dut.ena.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0

    async def tick(words=(None, None), delays=(8, 8), reset=False):
        nonlocal model, cycle
        dut.clk.value = 0
        dut.rst_n.value = int(not reset)
        dut.ena.value = 1
        valid = pair(words[0] is not None, words[1] is not None)
        data_in = (words[0] or 0) | ((words[1] or 0) << 4)
        returns = [p.due(cycle) for p in model.pool]
        dut.ui_in.value = data_in
        dut.uio_in.value = valid | (pair(*returns) << 2)
        await Timer(2, units="ns")

        req, selected, accepted, ready = plan = model.predict()
        if reset:
            ready, accepted = [False, False], [None, None]
        expected_flags = pair(*ready) | (pair(accepted[0] is not None,
                                                accepted[1] is not None) << 2)
        uio_out = int(dut.uio_out.value)
        assert int(dut.uio_oe.value) == 0xF0
        assert uio_out == expected_flags << 4, (
            f"cycle={cycle} words={words} expected flags={expected_flags:02x} got={uio_out:02x}")
        out_data = int(dut.uo_out.value)
        if reset:
            assert out_data == 0, f"cycle={cycle}: output data not zero during reset"
            score.reset(model)
            model = RouterModel()
        else:
            score.check(model, plan, words, returns, out_data)
            model.advance(words, ready, accepted, returns, cycle, delays)

        dut.clk.value = 1
        await Timer(3, units="ns")
        cycle += 1
        score.cycles += 1
        return ready

    async def stream(streams, rng=None, delays=(8, 8), budget=None):
        queues = [deque(s) for s in streams]
        held = [None, None]
        limit = budget or (sum(map(len, streams)) + 16) * 40
        saw_backpressure = False
        for _ in range(limit):
            for i in range(2):
                if held[i] is None and queues[i] and (rng is None or rng.random() < 0.8):
                    held[i] = queues[i].popleft()
            ready = await tick(held, delays)
            saw_backpressure |= any(held[i] is not None and not ready[i] for i in range(2))
            for i in range(2):
                if ready[i]:
                    held[i] = None
            if not any(queues) and held == [None, None] and not any(model.q):
                if not any(p.in_flight for p in model.pool):
                    assert not any(model.building)
                    assert not any(score.pending)
                    return saw_backpressure
        raise AssertionError("pin-level packet stream timed out")

    # Initialize all gate-level state through the public reset pin.
    await tick(reset=True)
    await tick(reset=True)

    # Both destinations, simultaneous independent traffic, and crossed routing.
    await stream([[0], [8]])
    await stream([[8], [0]])

    # Every payload length on both destinations, including header-only packets.
    sources = [[], []]
    rng = random.Random(0x4E414E4F)
    for dest in range(2):
        src = dest
        for length in range(8):
            payload = [rng.randrange(16) for _ in range(length)]
            sources[src].extend(packet(dest, payload))
    await stream(sources)

    # Persistent packet ownership and packet-level RR under same-output contention.
    await stream([
        packet(0, [1, 2, 3, 4, 5, 6, 7]) * 8,
        packet(0, []) * 8,
    ])

    # Delay credit returns to exhaust both output windows and fill an input FIFO.
    backpressure = await stream([
        packet(0, [i & 15 for i in range(7)]) * 5,
        packet(1, [15 - i for i in range(7)]) * 5,
    ], delays=(24, 24))
    assert backpressure, "expected input FIFO backpressure was not observed"

    # Reset while a packet is incomplete; buffered obligations are flushed by reset.
    await tick([7, None])
    await tick([3, None])
    await tick(reset=True)
    await tick(reset=True)

    # Reproducible end-to-end random packet traffic with independent stalls.
    seeds = [11, 29, 47, 83, 131, 197]
    for seed in seeds:
        rng = random.Random(seed)
        dut._log.info("random packet seed=%d", seed)
        generated = [[], []]
        for src in range(2):
            for _ in range(48):
                dest = rng.randrange(2)
                length = rng.randrange(8)
                generated[src].extend(packet(
                    dest, [rng.randrange(16) for _ in range(length)]))
        await stream(generated, rng, delays=(rng.randint(3, 13), rng.randint(3, 13)))

    assert score.sent == score.received + score.flushed
    assert score.completed > 0
    assert score.hits["fair/0"] > 0, "packet-level round-robin was not exercised"
    assert score.hits["blocked/0"] > 0 and score.hits["blocked/1"] > 0, (
        "both output credit windows must be exhausted")
    dut._log.info("cycles=%d input_flits=%d output_flits=%d packets=%d reset_flushed=%d",
                  score.cycles, score.sent, score.received, score.completed, score.flushed)
