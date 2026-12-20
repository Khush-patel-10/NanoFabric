"""Tag flits on arrival, then schedule buffered packet fragments independently."""
from collections import deque
from credit_model import CreditModel


class RouterModel:
    def __init__(self):
        self.q = [deque(), deque()]
        self.building = [None, None]
        self.service = [deque([0, 1]), deque([0, 1])]
        self.owner = [None, None]
        self.pool = [CreditModel(2), CreditModel(2)]

    def predict(self):
        requests, selected, accepted = [], [], []
        for d in range(2):
            req = [i for i in self.service[d] if self.q[i] and self.q[i][0][0][0] >> 3 == d]
            requests.append(req)
            src = self.owner[d] if self.owner[d] is not None else next(iter(req), None)
            selected.append(src if src in req else None)
            accepted.append(selected[d] if self.pool[d].free else None)
        ready = [len(self.q[i]) < 2 or i in accepted for i in range(2)]
        return requests, selected, accepted, ready

    def advance(self, offered, ready, accepted, returns, cycle, delays):
        for d, src in enumerate(accepted):
            self.pool[d].advance(src is not None, returns[d], cycle, delays[d], False, False)
            if src is None:
                continue
            packet, pos = self.q[src].popleft()
            if pos == packet[0] % 8:
                self.owner[d] = None
                self.service[d].remove(src)
                self.service[d].append(src)
            else:
                self.owner[d] = src
        for i, value in enumerate(offered):
            if value is None or not ready[i]:
                continue
            if self.building[i] is None:
                self.building[i] = []
            packet = self.building[i]
            self.q[i].append((packet, len(packet)))
            packet.append(value)
            if len(packet) == 1 + packet[0] % 8:
                self.building[i] = None
