"""GPIO-only tests of both watchdog assignments, with real credit starvation."""


async def offer(n, src, vc, flit):
    words = [None, None]
    words[src] = (vc, flit)
    flags, _ = await n.tick(*words)
    assert flags & (16 << src)


async def block(n, src, dst, vc):
    # Hold a local reservation with a missing payload. An arriving link
    # head then waits on ownership, starving only the next link flit.
    if src != dst:
        await offer(n,dst,vc,4*dst+1)
    await offer(n,src,vc,4*dst)
    await offer(n,src,vc,4*dst)


async def watchdog_cases(n, enabled):
    await n.reset()
    if not enabled:
        for cmd in (0xa2,0xa3,0xa4):
            await n.edge(cmd)
            await n.edge(0xa0,4)
            await n.edge(0xa1)
        return

    # (source, destination, VC) in timer bit order. For local traffic,
    # withhold the external return after filling the one-slot receiver.
    groups = (((0,0,0),(0,0,1),(1,1,0),(0,1,0)),
              ((1,0,0),(1,0,1),(1,1,1),(0,1,1)))
    for group, banks in enumerate(groups):
        for bit,(src,dst,vc) in enumerate(banks):
            await n.reset()
            await n.edge(0xa4,0)
            await n.capacity(1)
            if group:
                await n.edge(0xa3)
            await n.edge(0xa4,group)
            await block(n,src,dst,vc)
            limit = min(7,1+4*group+bit)
            await n.edge(0x88+limit)
            await n.edge(0x84,limit)
            for _ in range(limit):
                await n.edge(0x85)
                await n.edge(0xa2+group)  # same mapping must preserve progress
                await n.tick()
            await n.edge(0x85,1<<bit)
            await n.edge(0xa0,32)
            await n.edge(0xa2+group)
            for _ in range(8):
                await n.tick()
            await n.edge(0x85,1<<bit)
            await n.edge(0xa3-group)
            await n.edge(0xa4,1-group)
            if n.capture:
                await n.edge(0xa5, 0x88 + 4*group + bit)
            await n.edge(0x85)
            await n.edge(0xa0)
            await n.edge(0x88)
            if src != dst:
                await offer(n,dst,vc,7)
            await n.stream({})

    # Both VC0 and VC1 on B->A wait together. Switch with a partial
    # countdown and require the entire threshold after switching back.
    await n.reset()
    await n.capacity(1)
    for vc in (0,1):
        await block(n,1,0,vc)
    await n.edge(0x95)
    await n.edge(0xc7)
    await n.edge(0x92)
    await n.edge(0xa3)
    await n.edge(0x8a)
    await n.tick()
    await n.edge(0xa2)
    await n.tick()
    await n.tick()
    await n.edge(0x85)
    await n.edge(0xa3)
    await n.tick()
    await n.diagnostics()
    await n.edge(0x85)
    await n.tick()
    await n.edge(0x85,3)
    await n.tick()
    if n.capture:
        await n.edge(0xa5, 0x8c)  # timer 0 precedes timer 1
    await n.edge(0x99,1)  # two trips, one error-event edge
    await n.edge(0x86)
    await n.edge(0x85)
    await n.tick()
    await n.tick()
    await n.edge(0x85,3)
    await n.edge(0x99,2)
    await n.edge(0xa1)
    await n.edge(0x85)
    await n.edge(0x88)
    for vc in (0,1):
        await offer(n,0,vc,7)
    await n.stream({})

    # Disabled VC1 has no requests. Illegal offers raise the existing
    # protocol error but cannot start a timer.
    await n.edge(0xb8)
    n.dual = False
    await n.edge(0x89)
    await n.tick((1,4),(1,0))
    await n.tick()
    await n.edge(0xa0,8)
    await n.edge(0x85)
    await n.edge(0xa1)
    await n.edge(0xb9)
    n.dual = True

    # Simultaneous replacements in both directions with threshold one.
    for vc in (0,1):
        await n.reset()
        await n.edge(0xa3)
        await n.edge(0x89)
        for _ in range(12):
            words = [(vc,4),(vc,0)]
            await n.tick(*words, returns=n.due(words))
        await n.stream({})
        assert n.replacements == [11,11]
        await n.edge(0x85)
    n.dut._log.info('watchdog=8 banks, thresholds 1..7, simultaneous trips and rearm passed')
