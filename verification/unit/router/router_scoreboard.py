from collections import Counter, deque
from packet_model import PacketModel


class Scoreboard:
    def __init__(self):
        self.cycles = self.sent = self.received = self.flushed = self.completed = 0
        self.hits = Counter()
        self.goals = {f"packet/{i}/{d}/{n}" for i in range(2) for d in range(2) for n in range(8)}
        for d in range(2):
            for key in ("full_stall", "replace", "starved", "fair", "return_at_zero",
                        "blocked", "reset_locked", "reset_empty_credit"):
                self.goals.add(f"{key}/{d}")
            for n in range(3):
                self.goals.update([f"credit/{d}/{n}", f"occupancy/{d}/{n}"])
            for i in range(2):
                self.goals.add(f"contended/{d}/{i}")
        self.goals.update(("straight", "crossed", "idle", "reset_idle"))
        self.goals.update(("dual_reset", "dual_complete", "dual_block", "dual_recover"))
        for i in range(2):
            for name in ("independent", "starved_progress", "destination_change",
                         "stalled_last", "simultaneous_credit", "dual_pop"):
                self.goals.add(f"{name}/{i}")
        self.clear()

    def clear(self):
        self.sent_packets = [PacketModel(), PacketModel()]
        self.pending = [deque(), deque()]
        self.last_dest = [None, None]
        self.balance = [2, 2]
        self.rx = [PacketModel(), PacketModel()]
        self.waiting = [None, None]
        self.history = [[], []]

    def reset(self, m):
        for d in range(2):
            if m.owner[d] is not None:
                self.hits[f"reset_locked/{d}"] += 1
            if not m.pool[d].free:
                self.hits[f"reset_empty_credit/{d}"] += 1
        if not any(m.q) and m.owner == [None, None]:
            self.hits["reset_idle"] += 1
        if None not in m.owner and all(not p.free for p in m.pool):
            self.hits["dual_reset"] += 1
        self.flushed += sum(map(len, m.q))
        self.clear()

    def check(self, m, plan, offered, returns, data):
        req, sel, tx, ready = plan
        assert self.sent == self.received + self.flushed + sum(map(len, m.q))
        assert tx[0] is None or tx[0] != tx[1]
        if tx == [0, 1]:
            self.hits["straight"] += 1
        if tx == [1, 0]:
            self.hits["crossed"] += 1
        if sel == [None, None]:
            self.hits["idle"] += 1
        if None not in sel and tx == [None, None]:
            self.hits["dual_block"] += 1
            if all(returns):
                self.hits["dual_recover"] += 1
        completed = 0
        for d in range(2):
            if tx[d] is None and tx[1-d] is not None:
                if sel[d] is not None:
                    self.hits[f"independent/{d}"] += 1
                elif m.owner[d] is not None:
                    self.hits[f"starved_progress/{d}"] += 1
            if None not in tx:
                self.hits[f"dual_pop/{tx[0]}"] += 1
            n = len(m.pool[d].free)
            assert self.balance[d] == n
            if returns[d]:
                assert n < 2
                if tx[d] is not None:
                    self.hits[f"simultaneous_credit/{d}"] += 1
            self.balance[d] += int(returns[d]) - int(tx[d] is not None)
            assert 0 <= self.balance[d] <= 2
            self.hits[f"credit/{d}/{n}"] += 1
            self.hits[f"occupancy/{d}/{len(m.q[d])}"] += 1
            if offered[d] is not None:
                self.sent += ready[d]
                if len(m.q[d]) == 2:
                    event = "replace" if ready[d] else "full_stall"
                    self.hits[f"{event}/{d}"] += 1
            if m.owner[d] is not None and sel[d] is None and req[d]:
                self.hits[f"starved/{d}"] += 1
            if sel[d] is not None and not n:
                self.hits[f"blocked/{d}"] += 1
                if returns[d]:
                    self.hits[f"return_at_zero/{d}"] += 1
            word = (data >> (4*d)) & 15
            if sel[d] is None:
                assert word == 0
            else:
                packet, pos = m.q[sel[d]][0]
                if not n and pos and pos == packet[0] % 8:
                    self.hits[f"stalled_last/{d}"] += 1
                assert word == packet[pos], (self.cycles, d, packet, pos, word)
            src = tx[d]
            if self.waiting[d] is not None and n:
                assert src == self.waiting[d]
                self.hits[f"fair/{d}"] += 1
                self.waiting[d] = None
            if src is None:
                continue
            self.received += 1
            if len(req[d]) == 2 and pos == 0:
                self.hits[f"contended/{d}/{src}"] += 1
            assert len(self.rx[d].partial) == pos
            actual = self.rx[d].advance(word, True, False)
            assert (actual is not None) == (pos == packet[0] % 8)
            if actual is not None:
                assert actual == packet and actual[0] >> 3 == d
                assert self.pending[src] and self.pending[src].popleft() == actual, (
                    "packet ordering", self.cycles, src, actual)
                if self.last_dest[src] == 1-d:
                    self.hits[f"destination_change/{src}"] += 1
                self.last_dest[src] = d
                completed += 1
                self.completed += 1
                self.history[d].append(src)
                self.hits[f"packet/{src}/{d}/{pos}"] += 1
                if len(req[d]) == 2:
                    self.waiting[d] = 1-src
        if completed == 2:
            self.hits["dual_complete"] += 1
        for src in range(2):
            if offered[src] is not None and ready[src]:
                pkt = self.sent_packets[src].advance(offered[src], True, False)
                if pkt is not None:
                    self.pending[src].append(pkt)
