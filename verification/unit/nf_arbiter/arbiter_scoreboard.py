from collections import deque


class Scoreboard:
    def __init__(self):
        self.history = deque(maxlen=8)
        self.cycles = self.transfers = self.completed = self.fair_checks = 0
        self.bypassed = [False, False]
        self.active = None
        self.held = 0

    def check(self, grant, req, expected, ready, done, reset, owner):
        self.cycles += 1
        self.history.append((self.cycles, req, grant, expected, ready, done, owner))
        assert grant in (0, 1, 2) and not grant & ~req, self.history
        assert grant == expected, self.history
        if reset:
            self.bypassed = [False, False]
            self.active = None
            self.held = 0
            return
        assert self.held & req == self.held, "source withdrew a stalled flit"
        self.held = req & ~(grant if ready else 0)
        assert owner == self.active
        if owner is not None:
            assert grant in (0, 1 << owner)
        # A continuously requesting input bypassed by one completed packet
        # must receive the very next available service, regardless of elapsed cycles.
        for i in range(2):
            if self.bypassed[i] and ready:
                assert grant == 1 << i, self.history
                self.fair_checks += 1
                self.bypassed[i] = False
        if grant and ready:
            self.transfers += 1
            winner = grant - 1
            if done & grant:
                self.completed += 1
                self.active = None
                if req == 3:
                    self.bypassed[1 - winner] = True
            else:
                self.active = winner
