from collections import Counter
import json


class Coverage:
    def __init__(self):
        self.hits = Counter()
        self.previous_done = False
        self.goals = {f"complete/{dest}/{length}" for dest in range(2)
                      for length in range(8)}
        self.goals.update(f"{phase}/{event}" for phase in ("header", "body", "last")
                          for event in ("stall", "gap", "transfer", "reset"))
        self.goals.update(("consecutive_done", "next_header", "opposite_payload_msb"))

    def sample(self, partial, flit, valid, ready, reset, done):
        phase = "header" if not partial else ("last" if len(partial) == partial[0] % 8 else "body")
        event = "reset" if reset else "gap" if not valid else "stall" if not ready else "transfer"
        self.hits[f"{phase}/{event}"] += 1
        if event == "transfer":
            header = partial[0] if partial else flit
            if done:
                self.hits[f"complete/{header // 8}/{header % 8}"] += 1
            if self.previous_done and not partial:
                self.hits["next_header"] += 1
                if done:
                    self.hits["consecutive_done"] += 1
            if partial and (flit ^ header) & 8:
                self.hits["opposite_payload_msb"] += 1
        self.previous_done = done

    def save(self, board):
        missing = self.goals.difference(self.hits)
        assert not missing, missing
        with open("functional.json", "w") as stream:
            json.dump(dict(cycles=board.cycles, transfers=board.transfers,
                           packets=board.completed, bins=len(self.goals), hits=self.hits),
                      stream, indent=2, sort_keys=True)
