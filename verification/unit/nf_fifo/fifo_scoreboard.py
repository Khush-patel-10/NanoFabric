from collections import deque
from fifo_model import FifoModel


class Scoreboard:
    def __init__(self, depth):
        self.model = FifoModel(depth)
        self.history = deque(maxlen=8)
        self.cycle = self.sent = self.received = self.flushed = 0
        self.pending = None

    def check(self, dut, valid, data, ready, reset):
        self.cycle += 1
        accept, head = self.model.predict(ready, reset)
        expected = (int(accept), int(head is not None), head)
        actual = (int(dut.in_ready.value), int(dut.out_valid.value),
                  int(dut.out_data.value) if head is not None else None)
        self.history.append((self.cycle, valid, data, ready, reset, actual))
        assert actual == expected, (
            f"cycle={self.cycle} expected={expected} actual={actual} "
            f"queue={list(self.model.queue)} history={list(self.history)}")
        if self.pending is not None and not reset:
            assert valid and self.pending == data, "producer changed stalled data"
        self.pending = data if valid and not accept and not reset else None
        push, pop = valid and accept, ready and head is not None
        if reset:
            self.flushed += len(self.model.queue)
        self.sent += push
        self.received += pop
        self.model.advance(push, pop, data, reset)
        assert self.sent - self.received - self.flushed == len(self.model.queue)
        return push, pop
