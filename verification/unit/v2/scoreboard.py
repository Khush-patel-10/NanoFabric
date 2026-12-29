"""Independent conservation ledger, packet reassembly and scenario counts."""
from collections import Counter, deque


class Score:
    def __init__(self, model, capacity):
        self.cap = capacity
        self.hits = Counter()
        self.goals = {'straight','cross','blocked','replace','recover','excess','pause',
                      'reset_active','contend','backpressure','packet_lock','empty_lock',
                      'retry','consecutive','credit_stall','tail_wait','active_return'}
        if capacity > 1:
            self.goals.add('send_return')
        if model.vcs == 2:
            self.goals.update(('interleave','input_conflict','hol','two_returns','isolate'))
        for i,v in model.ids:
            self.goals.add(f'winner/{i}/{v}')
            for d in range(2):
                for length in range(4):
                    self.goals.add(f'packet/{i}/{v}/{d}/{length}')
            for n in range(model.depth+1):
                self.goals.add(f'fill/{i}/{v}/{n}')
            for n in range(capacity+1):
                self.goals.add(f'free/{i}/{v}/{n}')
        self.sent = self.received = self.flushed = self.complete = self.max_wait = 0
        self.reset(model)

    def reset(self, m):
        if m.owner and any(m.q.values()):
            self.hits['reset_active'] += 1
        self.flushed += sum(map(len, m.q.values()))
        self.pending = {k: deque() for k in m.ids}
        self.ingress = {k: [] for k in m.ids}
        self.egress = {b: [] for b in m.pool}
        self.balance = dict.fromkeys(m.pool, self.cap)
        self.wait = Counter()
        self.prev = set()
        self.rejected = set()

    def check_wait(self, m, k):
        assert self.wait[k] < len(m.ids), ('eligible starvation', k)

    def observe(self, m, plan, arrivals, offered, returns, outputs):
        heads, eligible, winners = plan
        hit = self.hits
        assert self.sent == self.received + self.flushed + sum(map(len,m.q.values()))
        stalls = set(offered) - arrivals.keys()
        if stalls:
            hit['backpressure'] += 1
        if self.rejected & arrivals.keys():
            hit['retry'] += 1
        self.rejected |= stalls
        self.rejected -= arrivals.keys()
        for k in m.ids:
            fill = len(m.q[k])
            hit[f'fill/{k[0]}/{k[1]}/{fill}'] += 1
            if fill == m.depth and k in arrivals and k in winners:
                hit['replace'] += 1
            self.wait[k] = self.wait[k]+1 if k in eligible and k not in winners else 0
            self.max_wait = max(self.max_wait, self.wait[k])
            self.check_wait(m, k)
        if len(winners)==2:
            hit['straight' if heads[winners[0]].bank//2 == winners[0][0] else 'cross'] += 1
        if len({k[0] for k in eligible}) < len(eligible):
            hit['input_conflict'] += 1
        if len({heads[k].bank//2 for k in eligible}) < len(eligible):
            hit['contend'] += 1
        for k,f in heads.items():
            if f.bank in m.owner and m.owner[f.bank] != k:
                hit['packet_lock'] += 1
                if m.owner[f.bank] not in heads:
                    hit['empty_lock'] += 1
            elif not self.balance[f.bank]:
                hit['credit_stall'] += 1
                if f.last and not f.start:
                    hit['tail_wait'] += 1
                if f.bank in returns:
                    hit['recover'] += 1
                if any(j[0]==k[0] for j in winners):
                    hit['hol'] += 1
                if any(heads[j].bank//2 == f.bank//2 for j in winners):
                    hit['isolate'] += 1
        if heads and not winners:
            hit['blocked'] += 1
        if returns and offered:
            hit['active_return'] += 1
        if any({d*2,d*2+1} <= returns for d in (0,1)):
            hit['two_returns'] += 1
        if self.prev & {k[0] for k in arrivals}:
            hit['consecutive'] += 1
        self.prev = {k[0] for k in arrivals}
        for b,n in self.balance.items():
            assert n == len(m.pool[b].free)
            hit[f'free/{b//2}/{b%2}/{n}'] += 1
            give = b in returns and n < self.cap
            if b in returns and not give:
                hit['excess'] += 1
            if give and b in outputs:
                hit['send_return'] += 1
            self.balance[b] += give - int(b in outputs)
            assert 0 <= self.balance[b] <= self.cap
        for k in winners:
            i,v = k
            hit[f'winner/{i}/{v}'] += 1
            b = heads[k].bank
            if (b^1) in m.owner:
                hit['interleave'] += 1
            assert k == self.pending[k][0][0]
            p = self.egress[b]
            p.append(outputs[b])
            self.received += 1
            if len(p) == (p[0]&3)+1:
                assert p[0]>>2 == b//2 and p == self.pending[k].popleft()[1]
                self.complete += 1
                hit[f'packet/{i}/{v}/{b//2}/{len(p)-1}'] += 1
                p.clear()
        for k, word in arrivals.items():
            self.sent += 1
            p = self.ingress[k]
            if not p:
                self.pending[k].append((k,p))
            p.append(word)
            if len(p)==(p[0]&3)+1:
                self.ingress[k] = []

    def drained(self):
        assert not any(self.pending.values()) and not any(self.egress.values())
        assert self.sent == self.received + self.flushed
        assert all(n == self.cap for n in self.balance.values())
