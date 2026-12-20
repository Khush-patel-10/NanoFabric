from collections import Counter
import json


def bucket(n):
    return max(k for k in (1, 2, 4, 8, 16) if n >= k)


class CreditCoverage:
    def __init__(self, depth):
        self.depth = depth
        self.blocked = 0
        self.legal, self.defensive = Counter(), Counter()
        self.goals, self.robust = set(), set()
        for n in range(depth + 1):
            self.goals.update((f"count/{n}", f"reset/{n}", f"outstanding/{depth-n}"))
            for req in range(2):
                for ret in range(2):
                    goal = f"inputs/{n}/{req}/{ret}"
                    if n == depth and ret:
                        self.robust.add(goal)
                    else:
                        self.goals.add(goal)
                self.goals.add(f"accept/{n}/{req if n else 0}")
            for nxt in range(max(n-1, 0), min(n+1, depth)+1):
                self.goals.add(f"transition/{n}/{nxt}")
        for req in range(2):
            self.goals.update((f"zero_request/{req}", f"reset_request/{req}"))
        self.goals.update(("max_return/0", "recover_blocked", "exhaust", "restore"))
        self.robust.update(("max_return/1", "excess_ignored", "max_balanced"))
        for n in (1, 2, 4, 8, 16):
            self.goals.update((f"latency/{n}", f"starved/{n}"))
        for event in ("00", "01", "10", "11"):
            if event != "11" or depth > 1:
                self.goals.add(f"accept_return/{event}")

    def sample(self, n, req, ret, reset, accepted, nxt, delay, defensive):
        h = self.defensive if defensive else self.legal
        a, r, t = int(accepted), int(ret), int(req)
        if reset:
            self.blocked = 0
            h[f"reset/{n}"] += 1
            h[f"reset_request/{t}"] += 1
            return
        h[f"inputs/{n}/{t}/{r}"] += 1
        if n == self.depth:
            h[f"max_return/{r}"] += 1
        if defensive:
            h["max_balanced" if accepted else "excess_ignored"] += 1
            return
        h[f"count/{n}"] += 1
        h[f"outstanding/{self.depth-n}"] += 1
        h[f"transition/{n}/{nxt}"] += 1
        h[f"accept/{n}/{a}"] += 1
        h[f"accept_return/{a}{r}"] += 1
        if n == 0:
            h[f"zero_request/{t}"] += 1
            if ret and req:
                h["recover_blocked"] += 1
        if n and not nxt:
            h["exhaust"] += 1
        if n < self.depth and nxt == self.depth:
            h["restore"] += 1
        if delay is not None:
            h[f"latency/{bucket(delay)}"] += 1
        self.blocked = self.blocked+1 if not n and req else 0
        if self.blocked:
            h[f"starved/{bucket(self.blocked)}"] += 1

    def save(self, board, trials):
        for goals, hits in ((self.goals, self.legal), (self.robust, self.defensive)):
            assert goals == set(hits), (goals - hits.keys(), hits.keys() - goals)
        stats = dict(depth=self.depth, legal=self.legal, defensive=self.defensive,
                     cycles=board.cycles, accepted=board.sent, credited=board.returned,
                     flushed=board.flushed, defensive_cycles=board.defensive,
                     ignored=board.ignored, seed_steps=trials)
        with open("functional.json", "w") as stream:
            json.dump(stats, stream, indent=2, sort_keys=True)
