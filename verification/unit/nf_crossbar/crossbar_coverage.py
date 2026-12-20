from collections import Counter
import json
from crossbar_model import domain


class Coverage:
    def __init__(self, width):
        self.size = 1 << width
        self.seen = bytearray(16 * self.size**2)
        self.routes = {k: Counter() for k in ("legal", "multi_hot", "duplicate")}
        self.transitions = Counter()
        self.activity = set()
        self.values = {(src, dst): set() for src in range(2) for dst in range(2)}
        self.duplicates = {0: set(), 1: set()}
        self.patterns = set()

    def exhaustive(self, a, b, s0, s1):
        encoding = 4*s0 + s1
        index = 16*(a*self.size + b) + encoding
        assert not self.seen[index], f"Repeated exhaustive vector {index}"
        self.seen[index] = 1
        kind = domain(s0, s1)
        self.routes[kind][encoding] += 1
        if kind == "legal":
            self.activity.add((encoding, bool(s0), bool(s1)))
            for dst, sel in enumerate((s0, s1)):
                if sel:
                    self.values[sel-1, dst].add((a, b)[sel-1])
        elif kind == "duplicate":
            self.duplicates[s0-1].add((a, b)[s0-1])
        else:
            pattern = "equal" if a == b else "complement" if a ^ b == self.size-1 else "other"
            self.patterns.add((s0 == 3, s1 == 3, pattern))

    def save(self, board, trials):
        assert all(self.seen), "Exhaustive vector missing"
        assert set(self.routes["legal"]) == {0, 1, 2, 4, 6, 8, 9}
        assert set(self.routes["duplicate"]) == {5, 10}
        assert set(self.routes["multi_hot"]) == {3, 7, 11, 12, 13, 14, 15}
        assert all(n == self.size**2 for c in self.routes.values() for n in c.values())
        assert len(self.transitions) == 256 and len(self.activity) == 7
        assert all(len(v) == self.size for v in (*self.values.values(), *self.duplicates.values()))
        assert len(self.patterns) == (6 if self.size == 2 else 9)
        data = dict(vectors=board.vectors, exhaustive=len(self.seen),
                    seed_vectors=trials, selection_counts=self.routes,
                    activity=sorted(self.activity), multi_hot_patterns=sorted(self.patterns),
                    source_dest_data={f"{i}->{j}":len(v) for (i,j),v in self.values.items()},
                    duplicate_data={k:len(v) for k,v in self.duplicates.items()},
                    transitions={f"{a}->{b}":n for (a,b),n in self.transitions.items()})
        with open("functional.json", "w") as out:
            json.dump(data, out)
