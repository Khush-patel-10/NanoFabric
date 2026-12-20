from collections import Counter
from itertools import product
import json


class Coverage:
    def __init__(self, depth, width):
        self.depth = depth
        self.mask = (1 << width) - 1
        self.patterns = {0, self.mask, self.mask // 3, self.mask ^ (self.mask // 3)}
        self.hits = Counter()
        self.reads = self.writes = self.stall = 0
        self.goals = set()
        for n in range(depth + 1):
            self.goals.add(f"reset/{n}")
            for v, r in product(range(2), repeat=2):
                self.goals.add(f"request/{n}/{v}/{r}")
                pop = int(n > 0 and r)
                push = int(v and (n < depth or pop))
                self.goals.add(f"operation/{n}/{push}/{pop}")
            if n:
                for length in (1, 2, 4, 8):
                    self.goals.add(f"stall/{n}/{length}")
        for pattern in self.patterns:
            self.goals.add(f"data/{pattern}")
        if width > 1:
            self.goals.add("data/other")
        if depth > 1:
            self.goals.update(["wrap/read", "wrap/write", "wrap/both",
                               "wrap/read-only", "wrap/write-only"])

    def sample(self, n, valid, ready, data, reset, push, pop):
        if reset:
            self.hits[f"reset/{n}"] += 1
            self.reads = self.writes = self.stall = 0
            return
        self.hits[f"request/{n}/{int(valid)}/{int(ready)}"] += 1
        self.hits[f"operation/{n}/{int(push)}/{int(pop)}"] += 1
        if push:
            self.hits[f"data/{data if data in self.patterns else 'other'}"] += 1
        self.stall = self.stall + 1 if n and not ready else 0
        if self.stall:
            bucket = max(k for k in (1, 2, 4, 8) if k <= self.stall)
            self.hits[f"stall/{n}/{bucket}"] += 1
        self.reads += pop
        self.writes += push
        if self.depth > 1:
            rd = pop and self.reads % self.depth == 0
            wr = push and self.writes % self.depth == 0
            if rd:
                self.hits["wrap/read"] += 1
            if wr:
                self.hits["wrap/write"] += 1
            if rd and wr:
                self.hits["wrap/both"] += 1
            if rd and not push:
                self.hits["wrap/read-only"] += 1
            if wr and not pop:
                self.hits["wrap/write-only"] += 1

    def save(self, board):
        missing = sorted(self.goals - self.hits.keys())
        with open("functional.json", "w") as report:
            json.dump(dict(cycles=board.cycle, sent=board.sent, received=board.received,
                           flushed=board.flushed, bins=len(self.goals), missing=missing,
                           hits=self.hits), report, indent=2, sort_keys=True)
        assert not missing, missing
