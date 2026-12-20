from packet_model import PacketModel


class Scoreboard:
    def __init__(self):
        self.model = PacketModel()
        self.pending = None
        self.stream = []
        self.cycles = self.transfers = self.completed = 0

    def check(self, dut, flit, valid, ready, reset):
        self.cycles += 1
        if self.pending is not None and not reset:
            assert valid and self.pending == flit, "source violated stalled handshake"
        expected = self.model.predict(flit, valid, ready, reset)
        # Before the first synchronous reset edge stored state is unspecified.
        if reset:
            for key in ("is_header", "dest", "out_flit"):
                del expected[key]
        actual = {key: int(getattr(dut, key).value) for key in expected}
        assert actual == expected, (
            f"cycle={self.cycles} partial={self.model.partial} "
            f"stimulus={(flit, valid, ready, reset)} expected={expected} got={actual}")
        self.pending = flit if valid and not ready and not reset else None
        accepted = valid and ready and not reset
        packet = self.model.advance(flit, accepted, reset)
        if reset:
            self.stream.clear()
        elif accepted:
            self.transfers += 1
            self.stream.append(actual["out_flit"])
            if actual["packet_done"]:
                assert self.stream == packet
                self.completed += 1
                self.stream.clear()
        return accepted
