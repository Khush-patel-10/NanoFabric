"""Short directed sequences sharing the policy test's edge and packet checks."""
from collections import Counter


async def exercise(tick, depth, maximum):
    unit = (1,)*4
    cfg = (3,unit,3)
    a,b = (0,0),(1,0)
    await tick(reset=True)
    if depth>1:
        # Deplete VC0, fill input 0 twice and input 1 once. RR prefers input 1.
        await tick(a,config=cfg)
        await tick(a,delay=4)
        await tick(a,a,delay=4)
        await tick(a)
        await tick()
        await tick()
        _,wins = await tick(config=cfg)
        assert wins==[(0,0)]
        return {'full_over_partial':True}

    # Only a spare credit can overturn the cursor here. T=0 promotes everyone.
    for t,expected in [(3,(1,0)),(0,(0,1))]:
        await tick(reset=True)
        await tick(None,b,config=(3,unit,t))
        await tick(b,a,delay=5)
        _,wins = await tick()
        assert wins==[expected]

    # VC0 has one free slot. Its sibling alternates output banks so every
    # competing VC1 head has two. Promotion must override that advantage.
    await tick(reset=True)
    await tick(a,config=cfg)
    await tick(a,delay=2)
    await tick(a,delay=20)
    await tick(b)
    trace = []
    for i in range(4):
        _,wins = await tick((1,4*(1-i%2)),config=cfg if i==0 else None)
        trace.append(wins[0][1])
    assert trace==[1,1,1,0], trace

    # A blocked VC0 saturates, then wins against a fresh two-credit VC1.
    await tick(reset=True)
    await tick(a,config=(3,unit,maximum))
    await tick(a,delay=maximum+4)
    await tick(None,a,delay=maximum+4)
    await tick(pause=True)
    for _ in range(maximum+1):
        _,wins = await tick()
        assert not wins
    _,wins = await tick(b)  # return is only usable on the following cycle
    assert not wins
    _,wins = await tick()
    assert wins==[(1,0)]
    await tick(reset=True)

    # Hold VC0 credit-starved while VC1 proceeds. Reset during an aged wait.
    await tick(a,config=cfg)
    await tick(a,delay=20)
    await tick(a,b,delay=20)
    for _ in range(5):
        _,wins = await tick(None,b)
        assert wins==[(1,1)]
    await tick(reset=True)

    # One packet retains its bank through all four policies and a paused update.
    await tick((0,3),config=cfg)
    await tick((0,7),a)
    await tick((0,5),config=(1,(3,1,1,1)))
    await tick(pause=True,config=(3,unit,1))
    await tick((0,4),config=(2,unit))
    await tick(config=(0,unit))
    await tick(config=cfg)

    result = {'threshold3_vc_grants':trace}
    for mode,ratio in [(0,1),(1,3),(2,1),(3,1)]:
        await tick(reset=True)
        pair = (a,b) if mode==2 else (a,a)
        await tick(*pair,config=(mode,(ratio,1,1,1)))
        counts = Counter()
        for _ in range(256):
            _,wins = await tick(*pair)
            counts[wins[0][0]] += 1
        split = [counts[0],counts[1]]
        assert split==[[128,128],[192,64],[0,256],[128,128]][mode]
        result[f'mode{mode}'] = split

    await tick(reset=True)
    pair = (b,(0,4))
    await tick(*pair,config=cfg)
    total = 0
    for _ in range(128):
        _,wins = await tick(*pair)
        total += len(wins)
    assert total==256
    result['dual_128_cycles'] = total
    return result
