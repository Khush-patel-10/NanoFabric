from crossbar_model import route


class Scoreboard:
    def __init__(self, width):
        self.width = width
        self.previous = None
        self.vectors = 0
        self.phase = "directed"

    def check(self, a, b, s0, s1, actual):
        expected = route(a, b, s0, s1)
        self.vectors += 1
        if expected != actual:
            masks = tuple(x ^ y for x, y in zip(actual, expected))
            raise AssertionError(
                f"width={self.width} phase={self.phase} vector={self.vectors} "
                f"inputs={(a,b)} selectors={(s0,s1)} expected={expected} "
                f"actual={actual} xor={masks} previous={self.previous}")
        if self.previous:
            x, y, p, q, old = self.previous
            for s, prior, data, last in zip((s0, s1), (p, q), actual, old):
                # Perturbations of the other selector and unselected inputs are irrelevant.
                if s == prior and (not s & 1 or a == x) and (not s & 2 or b == y):
                    assert data == last, (self.previous, a, b, s0, s1, actual)
        self.previous = (a, b, s0, s1, actual)
