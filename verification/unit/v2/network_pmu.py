"""Pin-only PMU checks shared by the RTL and hosted gate-level tests."""
from collections import deque


async def select(n, event):
    for command in (0x93, 0x95, 0xc0 | event):
        await n.edge(command)
    await n.edge(0x91, event)
    await n.edge(0x94)
    await n.edge(0x92)


async def pmu_cases(n):
    await n.reset()
    for command in (0x90, 0x91, 0x96, 0x99):
        await n.edge(command)
    if not n.extended:
        await n.edge(0x95)
        await n.edge(0xcf)
        await n.edge(0x91, 7)
        await n.reset()
        return

    # Independent hand totals, including two final flits on the same edge.
    for event, expected in enumerate((15, 11, 12, 14, 0, 22, 6, 13), 8):
        await select(n, event)
        start, before = n.cycle, n.events[event]
        await n.stream({(0,0): deque([7,0,4,7]*3)})
        await n.stream({(1,1): deque([1,7]*4)})
        await n.stream({(0,1): deque([0]*3), (1,0): deque([4]*3)})
        await n.stream({(0,1): deque([4]*3), (1,1): deque([0]*3)})
        assert n.events[event]-before == expected, (event, n.events[event]-before)
        await n.edge(0x99, expected)
        await n.edge(0x93)
        await n.edge(0x99, expected)
        await n.edge(0x96, n.cycle-start)

    # Local traffic spends the last external tokens. Both directions
    # wait for two edges, then replace heads in parallel on recovery.
    await n.capacity(1)
    await select(n, 12)
    await n.tick((0,0), (0,4))
    await n.tick((0,4), (0,0))
    await n.tick((0,4), (0,0))
    await n.tick()
    await n.edge(0x99, 1)
    await n.tick(returns={0,2})
    await n.edge(0x99, 2)
    await n.tick()
    await n.edge(0x99, 2)
    await n.stream({})

    await n.reset()
    await select(n, 13)
    start = n.cycle
    await n.stream({(0,0): deque([4]*130), (1,0): deque([0]*130)})
    await n.edge(0x93)
    await n.edge(0x90, 4)
    await n.edge(0x99, 2)  # 258 replacements
    elapsed = n.cycle-start
    for enabled in (False, True):
        if enabled:
            await n.edge(0x92)
        await n.stream({(0,0): deque([4]*2), (1,0): deque([0]*2)})
        await n.edge(0x99, 4 if enabled else 2)
        if not enabled:
            await n.edge(0x96, elapsed)
    await n.edge(0x95)
    await n.edge(0xce)
    await n.edge(0x91, 14)
    await n.edge(0x99, 4)  # live selector change retains the accumulated total
    await n.edge(0x94)
    await n.edge(0x90, 1)
    await n.edge(0x99)
    await n.stream({(0,0): deque([0]), (1,0): deque([4])})
    await n.edge(0x99, 2)
    await n.reset()
    for command in (0x90, 0x91, 0x96, 0x99):
        await n.edge(command)
    n.dut._log.info('extended PMU=8..15 directed counts, pause, wrap and live update checked')
