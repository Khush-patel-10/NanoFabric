from collections import Counter
import json


class Coverage:
    def __init__(self):
        self.hits = Counter()
        self.goals = {"state/free", "consecutive", "next_packet", "no_grant_done",
                      "other_done", "stalled_done", "late_contender"}
        self.last_done = False
        self.stall = 0
        for p in range(2):
            for r in range(4):
                self.goals.add(f"request_priority/{r}/{p}")
            for flag in range(2):
                for key in ("contention_winner", "completion_pending", "lock_stall",
                            "lock_competitor", "reset_owner", "sole_priority"):
                    self.goals.add(f"{key}/{p}/{flag}")
                for other in range(2):
                    self.goals.add(f"owner_gap_competitor/{p}/{flag}/{other}")
            for event in ("acquire", "release", "header_only", "final_stall", "credit",
                          "backpressure", "header_stall", "state"):
                self.goals.add(f"{event}/{p}")
            for length in range(8):
                self.goals.add(f"length_winner/{length}/{p}")
            for cat in ("zero", "one", "short", "medium", "max"):
                self.goals.add(f"category_winner/{cat}/{p}")
            for state in ("idle", "sole", "contention"):
                self.goals.add(f"reset_{state}/{p}")
        for length in (1, 2, 4, 8):
            self.goals.add(f"stall_duration/{length}")
        for a in range(8):
            for b in range(8):
                self.goals.add(f"pair/{a}/{b}")

    def sample(self, req, priority, owner, winner, ready, final, lengths, reset, reason):
        h = self.hits
        if owner is None:
            h["state/free"] += 1
            state = ("idle", "sole", "sole", "contention")[req]
            h[f"reset_{state}/{int(reset)}"] += 1
            if not reset:
                h[f"request_priority/{req}/{priority}"] += 1
                if req in (1, 2):
                    h[f"sole_priority/{priority}/{winner}"] += 1
                if req == 3 and ready:
                    h[f"pair/{lengths[0]}/{lengths[1]}"] += 1
        else:
            h[f"reset_owner/{owner}/{int(reset)}"] += 1
            if not reset:
                h[f"state/{owner}"] += 1
                gap = int(not (req & (1 << owner)))
                other = (req >> (1-owner)) & 1
                h[f"owner_gap_competitor/{owner}/{gap}/{other}"] += 1
        if not reset:
            # With no owner the competing input is relative to the provisional winner.
            if owner is not None or winner is not None:
                ref = owner if owner is not None else winner
                h[f"lock_competitor/{int(owner is not None)}/{(req >> (1-ref)) & 1}"] += 1
            if winner is not None:
                h[f"lock_stall/{int(owner is not None)}/{int(not ready)}"] += 1
                if ready:
                    h[f"contention_winner/{winner}/{int(req == 3)}"] += 1
                    if self.last_done:
                        h["next_packet"] += 1
                        if final:
                            h["consecutive"] += 1
                    if owner is None:
                        event = "header_only" if final else "acquire"
                        h[f"{event}/{winner}"] += 1
                    if final:
                        if owner is not None:
                            h[f"release/{owner}"] += 1
                        h[f"completion_pending/{winner}/{int(req == 3)}"] += 1
                        length = lengths[winner]
                        cat = ("zero","one","short","short","medium","medium","medium","max")[length]
                        h[f"length_winner/{length}/{winner}"] += 1
                        h[f"category_winner/{cat}/{winner}"] += 1
                elif owner is None:
                    h[f"header_stall/{winner}"] += 1
                else:
                    h[f"{reason}/{owner}"] += 1
                    if final:
                        h[f"final_stall/{owner}"] += 1
        self.stall = self.stall + 1 if winner is not None and not ready and not reset else 0
        if self.stall in (1, 2, 4, 8):
            h[f"stall_duration/{self.stall}"] += 1
        self.last_done = not reset and winner is not None and ready and final

    def save(self, board):
        missing = sorted(self.goals.difference(self.hits))
        assert not missing, missing
        assert self.goals == set(self.hits)
        with open("functional.json", "w") as stream:
            json.dump(dict(bins=len(self.goals), hits=self.hits, cycles=board.cycles,
                           transfers=board.transfers, completed=board.completed,
                           fairness_checks=board.fair_checks), stream, indent=2, sort_keys=True)
