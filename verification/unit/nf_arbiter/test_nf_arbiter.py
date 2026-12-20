import random
import cocotb
from cocotb.triggers import Timer
from arbiter_model import ArbiterModel
from arbiter_scoreboard import Scoreboard
from arbiter_coverage import Coverage


@cocotb.test()
async def arbitration(dut):
    model, board, cov = ArbiterModel(), Scoreboard(), Coverage()
    lengths = [0, 0]
    dut.clk.value = 0
    settle = Timer(2, units="ns")

    async def tick(req=0, ready=True, reset=False, reason="backpressure", extra=0):
        owner = model.owner
        winner = None if reset else model.choose(req)
        expected = 0 if winner is None else 1 << winner
        final = winner is not None and model.final(winner, lengths)
        valid_done = expected if ready and final else 0
        header = 3 if owner is None else 3 ^ (1 << owner)
        dut.rst_n.value = not reset
        dut.req.value = req
        dut.is_header.value = header
        # Perturb feedback before presenting the sampled values.
        dut.out_ready.value = not ready
        dut.packet_done.value = 0
        await settle
        provisional = int(dut.grant.value)
        dut.out_ready.value = ready
        dut.packet_done.value = valid_done | extra
        await settle
        grant = int(dut.grant.value)
        assert provisional == grant, "feedback changed selection"
        board.check(grant, req, expected, ready, valid_done, reset, owner)
        cov.sample(req, model.order[0], owner, winner, ready, final, lengths, reset, reason)
        if reset:
            model.reset()
        elif ready and winner is not None:
            model.accept(winner, lengths)
        dut.clk.value = 1
        await settle
        # Supplemental state checks catch otherwise invisible rotations while locked.
        assert int(dut.rr_priority.value) == model.order[0], board.history
        assert int(dut.locked.value) == (model.owner is not None), board.history
        if reset or model.owner is not None:
            assert int(dut.owner.value) == (model.owner or 0), board.history
        dut.clk.value = 0
        return winner if ready else None

    # Idle, contention, sole requests, reset and both service orders.
    for p in range(2):
        for req in range(4):
            await tick(reset=True)
            if p:
                await tick(1)
            await tick(req)
            await tick(req, reset=True)

    for i in range(2):
        own, other = 1 << i, 1 << (1-i)
        lengths[:] = [0, 0]
        await tick(reset=True)
        if i:
            await tick(1)
        # The nonpreferred request arrives first but cannot reserve the port.
        await tick(other, False)
        assert await tick(3) == i
        cov.hits["late_contender"] += 1
        await tick(other)
        lengths[i] = 2
        await tick(own, False)
        await tick(own)
        await tick(0)
        for _ in range(12):
            await tick(other)
        for reason in ("backpressure", "credit"):
            for _ in range(12):
                await tick(3, False, reason=reason)
        await tick(3)
        # Negative test: spurious completion while stalled must be ignored.
        await tick(3, False, extra=own)
        cov.hits["stalled_done"] += 1
        await tick(3, False)
        await tick(3)
        await tick(other)
        # An unrelated output's completion must not close this packet.
        await tick(own, extra=other)
        cov.hits["other_done"] += 1
        await tick(0, extra=other)
        cov.hits["no_grant_done"] += 1
        await tick(own)
        await tick(3, reset=True)
        await tick(0)

    # All pairs finish without bubbles. A packet of length L uses L+1 edges.
    for a in range(8):
        for b in range(8):
            await tick(reset=True)
            lengths[:] = [a, b]
            for i in (0, 1):
                for _ in range(lengths[i]+1):
                    assert await tick(3) == i

    # Unequal service time, equal service opportunities under continuous contention.
    await tick(reset=True)
    lengths[:] = [7, 0]
    before = board.completed
    for pkt in range(1000):
        i = pkt % 2
        for _ in range(lengths[i]+1):
            assert await tick(3) == i
    assert board.completed - before == 1000

    profiles = [(0.5,0.5,0.8), (0.95,0.95,0.9), (0.95,0.2,0.8),
                (0.2,0.95,0.8), (0.9,0.9,0.15), (1,1,1), (0.1,0.1,0.9)]
    for seed, count in [(s, 5000) for s in range(20)] + [(100, 100000)]:
        dut._log.info("seed=%d cycles=%d", seed, count)
        rng = random.Random(seed)
        await tick(reset=True)
        pending = 0
        active = [False, False]
        for cycle in range(count):
            if cycle % 32 == 0:
                profile = rng.choice(profiles) if seed >= 14 else profiles[seed % 7]
            if seed >= 17 and rng.random() < 0.003:
                await tick(pending, reset=True)
                pending = 0
                active = [False, False]
                continue
            for i in range(2):
                if not pending & (1 << i) and rng.random() < profile[i]:
                    if not active[i]:
                        lengths[i] = rng.randrange(8)
                        active[i] = True
                    pending |= 1 << i
            accepted = await tick(pending, rng.random() < profile[2],
                                  reason=rng.choice(("backpressure", "credit")))
            if accepted is not None:
                pending &= ~(1 << accepted)
                active[accepted] = model.owner == accepted
        while any(active):
            accepted = await tick(int(active[0]) + 2*int(active[1]))
            active[accepted] = model.owner == accepted
        await tick()
        assert board.active is None and not any(board.bypassed)
    cov.save(board)
