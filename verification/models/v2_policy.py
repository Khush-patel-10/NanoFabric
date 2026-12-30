"""Service-list oracle. Count flits already served, independent of RTL countdown."""
from v2_model import Model


class PolicyModel(Model):
    def __init__(self, wrr, qos, adaptive=False, depth=1):
        super().__init__(2,depth,2)
        self.support = (True,wrr,qos,adaptive)
        self.epoch = 0
        self.since = dict.fromkeys(self.ids,0)
        self.threshold = 0
        self.mode = 0
        self.dual = True
        self.high_vc = 1
        self.weights = dict.fromkeys(self.ids,1)
        self.used = 0
        self.partners = [list(),list()]
        self.next_vc = [0,0]

    def configure(self, mode, weights, threshold=0):
        self.threshold = threshold
        self.since = dict.fromkeys(self.ids,self.epoch)
        self.mode = mode if self.support[mode] else 0
        self.weights = dict(zip(self.ids,weights))
        self.used = 0
        self.partners = [list(),list()]
        if self.mode!=1:
            self.next_vc = [0,0]

    def rank(self, k):
        if self.epoch-self.since[k] >= self.threshold:
            return 3
        if self.slots[k]>1 and len(self.q[k])==self.slots[k]:
            return 2
        return int(len(self.pool[self.q[k][0].bank].free)>1)

    def schedule(self):
        heads, eligible, _ = super().schedule()
        if self.mode == 2 and self.high_vc is not None:
            eligible.sort(key=lambda k: k[1]!=self.high_vc)  # stable within each class
        if self.mode == 3:
            eligible.sort(key=self.rank, reverse=True)
        chosen = eligible[:1]
        if chosen:
            a = chosen[0]
            others = [k for k in eligible if k[0]!=a[0] and
                      heads[k].bank//2 != heads[a].bank//2]
            if self.mode==1:
                others.sort(key=lambda k:k[1]!=self.next_vc[k[0]])
            chosen.extend(others[:1])
        return heads, eligible, chosen

    def advance(self, arrivals, winners, returns, cycle, latency, refills=()):
        self.epoch += 1
        for k in self.ids:
            if self.mode!=3 or not self.q[k] or k in winners or k in refills:
                self.since[k] = self.epoch
        if self.mode==1 and len(winners)==2:
            i,v = winners[1]
            # Represent a partner visit as a list of unserved flit tickets.
            if not self.partners[i] or self.partners[i][0]!=v:
                self.partners[i] = [v]*self.weights[i,v]
            self.partners[i].pop()
            self.next_vc[i] = v if self.partners[i] else 1-v
        if winners:
            k = winners[0]
            self.used = self.used+1 if self.order[0]==k else 1
            if self.mode!=1 or self.used>=self.weights[k]:
                self.used = 0
        super().advance(arrivals,winners,returns,cycle,latency,refills)
        if winners and self.used:
            self.order.rotate(1)  # continue the winning visit
