from collections import deque


class Scoreboard:
    def __init__(self, depth):
        self.depth = depth
        self.cycles = self.sent = self.returned = self.flushed = 0
        self.defensive = self.ignored = 0
        self.history = deque(maxlen=8)
        self.seed = "directed"

    def before(self, dut, expected, count, request, returned, reset):
        actual = int(dut.credit_available.value), int(dut.tx_accept.value)
        self.history.append((self.cycles, count, request, returned, reset, actual))
        assert actual == expected, (self.seed, expected, self.history)
        assert actual[1] == (request and count > 0 and not reset)
        if self.cycles:
            assert int(dut.credit_count.value) == count, "state changed before rising edge"

    def after(self, dut, model, count, accepted, returned, reset, defensive):
        self.cycles += 1
        value = int(dut.credit_count.value)
        assert 0 <= value <= self.depth
        assert value == len(model.free), (self.seed, self.history, value, model.free)
        if reset:
            self.flushed += self.depth - count
            assert value == self.depth
        else:
            self.sent += accepted
            self.defensive += defensive
            self.ignored += defensive and not accepted
            self.returned += returned and (not defensive or accepted)
            if value < count:
                assert accepted and not returned
            if accepted and returned:
                assert value == count
        assert self.sent - self.returned - self.flushed == len(model.in_flight)
        assert value + len(model.in_flight) == self.depth
