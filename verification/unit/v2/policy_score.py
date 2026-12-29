"""Phase 3 coverage measured after checking both grants and the TT pins."""
from scoreboard import Score


class PolicyScore(Score):
    def __init__(self, m, limit):
        super().__init__(m,2)
        # Phase 2 has its own independent plan. Only reuse its traffic ledger.
        self.goals = {'owner_gap','interleave_vc','input_collision','active_reset',
                      'switch_locked','pause_locked','blocked_high','dual_conflict'}
        self.limit = limit
        for mode in range(4):
            for other in range(4):
                self.goals.add(f'change/{mode}/{other}')
            for v in range(2):
                for level in range(3):
                    self.goals.add(f'credit/{mode}/{v}/{level}')
                for role in ('primary','secondary'):
                    self.goals.add(f'accepted/{mode}/{v}/{role}')
                self.goals.add(f'tie/{mode}/{v}')
            for kind in ('straight','crossed'):
                self.goals.add(f'dual/{mode}/{kind}')
        if m.support[1]:
            self.goals.update(['skip_empty','skip_blocked','reload','partial_restart',
                               'restart_idle','end_visit','two_weighted'])
            for weight in range(1,limit+1):
                for v in range(2):
                    self.goals.add(f'weighted_tie/{v}/{weight}')
        if m.support[2]:
            self.goals.update(['prefer_high','low_only','secondary_priority','starvation_window'])

    def check_wait(self, m, k):
        if m.mode==3:
            assert self.wait[k] < m.threshold+len(m.ids), ('adaptive wait',k,self.wait[k])
            return
        strict = m.mode==2 and m.high_vc is not None
        if strict and k[1]!=m.high_vc:
            return
        bound = (sum(w for j,w in m.weights.items() if j!=k) if m.mode==1
                 else 1 if strict else len(m.ids)-1)
        assert self.wait[k] <= bound, ('wait',k,self.wait[k],bound)

    def sample(self, raw, m, plan):
        heads, eligible, winners = plan
        hit = self.hits
        for k,f in heads.items():
            n = len(m.pool[f.bank].free)
            hit[f'credit/{raw}/{k[1]}/{n}'] += 1
            if f.bank in m.owner and m.owner[f.bank] not in heads:
                hit['owner_gap'] += 1
            if raw==2 and k[1] and not n and any(j[1]==0 and heads[j].bank//2==f.bank//2
                                                 for j in winners):
                hit['blocked_high'] += 1
        if len({k[0] for k in eligible}) < len(eligible):
            hit['input_collision'] += 1
        if not winners:
            return
        first = winners[0]
        if len(winners)==2:
            hit[f'dual/{raw}/'+('straight' if first[0]==heads[first].bank//2 else 'crossed')] += 1
            if len(eligible)>2:
                hit['dual_conflict'] += 1
            if m.mode==1:
                hit['two_weighted'] += 1
        for idx,k in enumerate(winners):
            b = heads[k].bank
            if (b^1) in m.owner:
                hit['interleave_vc'] += 1
            role = 'secondary' if idx else 'primary'
            hit[f'accepted/{raw}/{k[1]}/{role}'] += 1
            if not idx and any(j!=k and heads[j].bank==b for j in eligible):
                hit[f'tie/{raw}/{k[1]}'] += 1
                if m.mode==1:
                    hit[f'weighted_tie/{k[1]}/{m.weights[k]}'] += 1
        if m.mode==1:
            prior = m.order[0]
            if m.used and prior!=first:
                hit['skip_empty' if prior not in heads else 'skip_blocked'] += 1
            served = m.used+1 if prior==first else 1
            if served==1 and m.weights[first]>1:
                hit['reload'] += 1
            if served==m.weights[first] and served>1:
                hit['end_visit'] += 1
        if m.mode==2 and m.high_vc==1:
            if first[1] and any(k[1]==0 and heads[k].bank//2==heads[first].bank//2 for k in eligible):
                hit['prefer_high'] += 1
            if not any(k[1] for k in eligible):
                hit['low_only'] += 1
            if len(winners)==2 and winners[1][1]:
                i = winners[1][0]
                if (i,0) in eligible and heads[i,0].bank//2==heads[winners[1]].bank//2:
                    hit['secondary_priority'] += 1
