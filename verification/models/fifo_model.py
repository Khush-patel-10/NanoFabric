from collections import deque


class FifoModel:
    def __init__(self, depth):
        self.depth = depth
        self.queue = deque()

    def predict(self, ready, reset):
        if reset:
            return False, None
        head = self.queue[0] if self.queue else None
        return len(self.queue) < self.depth or ready, head

    def advance(self, push, pop, data, reset):
        if reset:
            self.queue.clear()
            return
        if pop:
            self.queue.popleft()
        if push:
            self.queue.append(data)
        assert len(self.queue) <= self.depth
