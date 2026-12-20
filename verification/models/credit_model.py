"""Token ownership model with a single-lane, positive-latency return path."""
from collections import deque


class CreditModel:
    def __init__(self, depth):
        self.tokens = frozenset(range(depth))
        self.reset()

    def reset(self):
        self.free = list(self.tokens)
        self.in_flight = deque()

    def due(self, cycle):
        return bool(self.in_flight and self.in_flight[0][1] <= cycle)

    def predict(self, request, reset):
        available = bool(self.free) and not reset
        return available, available and request

    def advance(self, accepted, returned, cycle, delay, reset, defensive):
        if reset:
            self.reset()
            return None
        assert defensive == (returned and not self.in_flight)
        # Spend only a token owned before the edge. A defensive return at
        # capacity cancels a concurrent send, or is discarded if idle.
        if accepted:
            token = self.free.pop()
            self.in_flight.append((token, cycle + delay, cycle))
        latency = None
        if returned and self.in_flight:
            token, _, sent = self.in_flight.popleft()
            self.free.append(token)
            latency = cycle - sent
        owned = self.free + [entry[0] for entry in self.in_flight]
        assert len(owned) == len(self.tokens) and set(owned) == self.tokens
        return latency
