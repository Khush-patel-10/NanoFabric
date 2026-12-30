"""Ingress packet tagging, independent output reservations and token ownership."""
from collections import deque
from typing import NamedTuple
from credit_model import CreditModel


class Tag(NamedTuple):
    bank: int
    start: bool
    last: bool
    value: int


class Model:
    def __init__(self, vcs, depth, capacity):
        self.vcs, self.depth = vcs, depth
        self.ids = [(i, v) for i in range(2) for v in range(vcs)]
        self.slots = dict.fromkeys(self.ids, depth)
        self.order = deque(self.ids)
        self.q = {k: deque() for k in self.ids}
        self.packet = {k: [] for k in self.ids}
        self.pool = {2*d+v: CreditModel(capacity) for d, v in self.ids}
        self.owner = {}
        self.link_rr = False
        self.turn = [0,0]

    def schedule(self):
        heads = {k: self.q[k][0] for k in self.order if self.q[k]}
        eligible = []
        for k, f in heads.items():
            grantable = f.bank not in self.owner if f.start else self.owner.get(f.bank) == k
            if grantable and self.pool[f.bank].free:
                eligible.append(k)
        if self.link_rr and getattr(self, 'mode', 0)==0:
            port = self.order[0][0]
            eligible.sort(key=lambda k:(k[0]!=port, k[1]!=self.turn[k[0]]))
        # Enumerate compatible partners in service order, including no partner.
        winners = []
        if eligible:
            a = eligible[0]
            winners.append(a)
            for b in eligible[1:]:
                if a[0] != b[0] and heads[a].bank // 2 != heads[b].bank // 2:
                    winners.append(b)
                    break
        return heads, eligible, winners

    def replacements(self, src, heads, wins, peer_wins):
        # Match released receive slots to unscheduled heads. Use both original
        # schedules and both resource sets, independently of the RTL shortcut.
        extra = []
        for k,t in heads.items():
            if k[0]!=src or t.bank//2==src or k not in peer_wins:
                continue
            if any(w[0]==src or heads[w].bank//2!=src for w in wins):
                continue
            if self.pool[t.bank].free:
                continue
            owner = self.owner.get(t.bank)
            if (t.start and owner is None) or (not t.start and owner==k):
                extra.append(k)
        assert len(extra)<=1
        return extra

    def advance(self, arrivals, winners, returns, cycle, latency, refills=()):
        sent = set()
        recycled = {self.q[k][0].bank for k in refills}
        for k in (*winners, *refills):
            f = self.q[k].popleft()
            sent.add(f.bank)
            if f.last:
                self.owner.pop(f.bank, None)
            else:
                self.owner[f.bank] = k
        if self.link_rr:
            for i,v in (*winners, *refills):
                self.turn[i] = 1-v
        if winners:
            if self.link_rr and getattr(self, 'mode', 0)==0:
                self.order.rotate(-self.order.index((1-winners[0][0],0)))
            else:
                self.order.rotate(-self.order.index(winners[0])-1)
        for b, pool in self.pool.items():
            if b in recycled:
                # Retire the previous token before reissuing the exact slot.
                assert b in returns and not pool.free and len(pool.in_flight)==1
                pool.advance(False, True, cycle, latency[b], False, False)
            # Filter a spurious pulse before the V1 token model sees a send.
            pool.advance(b in sent, b in returns and bool(pool.in_flight),
                         cycle, latency[b], False, False)
        for k, data in arrivals.items():
            pkt = self.packet[k]
            pkt.append(data)
            last = len(pkt) == 1 + pkt[0] % 4
            self.q[k].append(Tag(2*(pkt[0]//4)+k[1], len(pkt)==1, last, data))
            if last:
                pkt.clear()
            assert len(self.q[k]) <= self.slots[k]
