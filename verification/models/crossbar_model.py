"""Stateless reference using selector indexing rather than replicated masks."""


def route(a, b, s0, s1):
    choices = (0, a, b, a | b)
    return choices[s0], choices[s1]


def domain(s0, s1):
    if 3 in (s0, s1):
        return "multi_hot"
    if s0 == s1 and s0:
        return "duplicate"
    return "legal"
