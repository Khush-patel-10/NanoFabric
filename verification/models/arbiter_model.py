from collections import deque


class ArbiterModel:
    """Service order plus a list of outstanding payload positions per input."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.order = deque([0, 1])
        self.payloads = [deque(), deque()]

    @property
    def owner(self):
        return next((i for i in self.order if self.payloads[i]), None)

    def choose(self, req):
        candidates = self.order if self.owner is None else [self.owner]
        return next((i for i in candidates if req & (1 << i)), None)

    def final(self, i, lengths):
        return len(self.payloads[i]) == 1 if self.payloads[i] else lengths[i] == 0

    def accept(self, i, lengths):
        if self.payloads[i]:
            self.payloads[i].popleft()
        else:
            self.payloads[i].extend(range(lengths[i]))
        if not self.payloads[i]:
            self.order.remove(i)
            self.order.append(i)
