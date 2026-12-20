class PacketModel:
    """Reconstruct packets as lists. The header defines the total packet size."""

    def __init__(self):
        self.partial = []

    def predict(self, flit, valid, ready, reset):
        packet = self.partial + [flit]
        size = 1 + packet[0] % 8
        accepted = valid and ready and not reset
        return dict(in_ready=ready and not reset, out_valid=valid and not reset,
                    out_flit=flit, is_header=not self.partial,
                    dest=packet[0] // 8, packet_done=accepted and len(packet) == size)

    def advance(self, flit, accepted, reset):
        if reset:
            self.partial.clear()
        elif accepted:
            self.partial.append(flit)
            if len(self.partial) == 1 + self.partial[0] % 8:
                packet, self.partial = self.partial, []
                return packet
        return None
