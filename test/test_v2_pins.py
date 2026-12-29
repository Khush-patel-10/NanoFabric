"""P6 submission smoke test. Drive and observe only the eight TT port groups."""
from collections import deque
from random import Random

import cocotb
from cocotb.triggers import Timer

from config_link import ConfigLink
from link import encode
from pmu_cases import Monitor
from policy_score import PolicyScore
from v2_policy import PolicyModel


@cocotb.test()
async def nanofabric_v2(dut):
    dut.ena.value = 1
    dut.clk.value = 0
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    for _ in range(2):
        await Timer(10, units="ns")
        dut.clk.value = 1
        await Timer(10, units="ns")
        dut.clk.value = 0

    model = PolicyModel(True, True, True)
    score = PolicyScore(model, 4)
    link = ConfigLink(dut)
    monitor = Monitor(link)
    await link.check(0, 0)
    await monitor.select(0, 1)
    await monitor.run()
    rng = Random(0x4E4632)
    cycle = 0
    for mode in range(4):
        weights = (3, 1, 2, 4)
        await link.write(mode, weights, 3)
        model.configure(mode, weights, 3)
        score.wait.clear()
        pending = {k: deque() for k in model.ids}
        for (i, v), stream in pending.items():
            for packet in range(8):
                length = packet % 4
                stream.append(((i ^ v ^ (packet // 4)) << 2) | length)
                stream.extend(rng.randrange(8) for _ in range(length))

        for _ in range(1024):
            words, returns = [], set()
            for i in range(2):
                vcs = [v for v in (0, 1) if pending[i, v]]
                v = rng.choice(vcs) if vcs else None
                words.append(None if v is None else (v, pending[i, v][0]))
                due = [b for b in (2*i, 2*i+1) if model.pool[b].due(cycle)]
                returns.update(due if v is None else due[:1])

            ui, ops = encode(words, returns)
            dut.ui_in.value = ui
            dut.uio_in.value = ops
            await Timer(10, units="ns")
            heads, _, wins = plan = model.schedule()
            offers = {(i, w[0]): w[1] for i, w in enumerate(words) if w is not None}
            arrivals = {k: w for k, w in offers.items() if not model.q[k] or k in wins}
            expected = {heads[k].bank: heads[k].value for k in wins}
            flags = sum(16 << i for i, v in arrivals) | sum(64 << (b//2) for b in expected)
            assert int(dut.uio_oe.value) == 0xf0
            assert int(dut.uio_out.value) == flags, (cycle, flags, dut.uio_out.value)
            # Only committed lanes carry meaningful data.
            outputs = {}
            for d in (0, 1):
                if flags & (64 << d):
                    start = 4 * (1-d)  # Cocotb binstr lists the MSB first.
                    symbol = int(dut.uo_out.value.binstr[start:start+4], 2)
                    outputs[2*d + (symbol >> 3)] = symbol & 7
            assert outputs == expected, (cycle, outputs, expected)
            score.observe(model, plan, arrivals, offers, returns, outputs)
            monitor.sample(model, plan)
            model.advance(arrivals, wins, returns, cycle, {b: rng.randint(1, 5) for b in model.pool})
            for k in arrivals:
                pending[k].popleft()
            dut.clk.value = 1
            await Timer(10, units="ns")
            dut.clk.value = 0
            cycle += 1
            if not any(pending.values()) and not any(model.q.values()) and not any(
                    p.in_flight for p in model.pool.values()):
                score.drained()
                break
        else:
            raise AssertionError(f"Mode {mode} failed to drain")
        await monitor.check()
        await link.edge(0xa0)  # legal traffic must leave all sticky bits clear

    assert score.complete == 128 and score.received == 320
    assert all(score.hits[k] for k in ('straight', 'cross', 'credit_stall', 'packet_lock'))
    await monitor.select(7,7)
    await monitor.clear()
    await link.edge(0xaf)
    monitor.fault()
    await link.edge(0xa0,4)
    await link.edge(0xa1)
    await link.edge(0xa0)
    await monitor.check()
    dut._log.info("Checked %d packets and %d flits over all four modes",score.complete,score.received)
