"""Endpoint encoder. None denotes no offer. Returns are bank IDs 2*d+v."""
from itertools import product


def encode(words, returns):
    ui = ops = 0
    for i, item in enumerate(words):
        mask = sum(1 << v for v in range(2) if 2*i+v in returns)
        if item is None:
            symbol, op = mask, 0
        else:
            v, flit = item
            assert mask != 3 and 0 <= flit < 8 and v in (0, 1)
            symbol, op = v*8 + flit, 1 + mask
        ui |= symbol << (4*i)
        ops |= op << (2*i)
    return ui, ops


def check_space(vcs):
    # Construct all legal transactions, then classify the entire pin space
    # independently by the reserved prefixes and legal lane symbols.
    states = [(None, mask) for mask in range(1 << vcs)]
    states += [((v, f), mask) for v in range(vcs) for f in range(8)
               for mask in [0, 1, 2][:vcs+1]]
    seen = set()
    for a, b in product(states, repeat=2):
        ret = {k for k in range(4) if (a[1] | b[1] << 2) >> k & 1}
        code = encode([a[0], b[0]], ret)
        assert code not in seen
        seen.add(code)
    counts = dict(data=0, reserved=0, read=0, write=0, invalid=0)
    for ui, ops in product(range(256), range(16)):
        if ops == 0 and ui >= 64:
            kind = ('reserved', 'read', 'write')[(ui >> 6)-1]
        else:
            kind = 'data'
            for i in range(2):
                n, op = (ui >> (4*i)) & 15, (ops >> (2*i)) & 3
                if (n >= 1 << vcs if not op else n >= 8*vcs or op > vcs+1):
                    kind = 'invalid'
        assert ((ui, ops) in seen) == (kind == 'data')
        counts[kind] += 1
    return counts


if __name__ == '__main__':
    for n in (1, 2):
        print(n, check_space(n))
