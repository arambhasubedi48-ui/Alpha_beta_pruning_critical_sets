"""Reversible trade supports. A move is a single bit in row-major order."""


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


class Incremental:
    def __init__(self, root, rules):
        self.state = self.legal = root
        self.support = list(rules)
        self.count = [r.bit_count() for r in rules]
        self.incident = {b: [] for b in bits(root)}
        self.forced = dict.fromkeys(self.incident, 0)
        self.pressure = self.forced.copy()
        self.partners = self.forced.copy()
        self.pairs = {}
        for i, mask in enumerate(rules):
            for b in bits(mask):
                self.incident[b].append(i)
            self._change(mask, self.count[i], 1)

    def _change(self, mask, size, delta):
        """Register (+1) or unregister (-1) a support's contribution."""
        if size == 1:
            self.forced[mask] += delta
            if self.forced[mask]:
                self.legal &= ~mask
            else:
                self.legal |= mask
        elif size == 2:
            multiplicity = self.pairs.get(mask, 0) + delta
            if multiplicity:
                self.pairs[mask] = multiplicity
            else:
                del self.pairs[mask]
            # Toggle adjacency only on the first insertion or last removal.
            if multiplicity == 0 or (delta == 1 and multiplicity == 1):
                a = mask & -mask
                b = mask ^ a
                self.partners[a] ^= b
                self.partners[b] ^= a
        elif size == 3:
            for b in bits(mask):
                self.pressure[b] += delta

    def toggle(self, move):
        """The same operation undoes a legal removal, in stack order."""
        delta = -1 if self.state & move else 1
        self.state ^= move
        self.legal ^= move
        for i in self.incident[move]:
            old = self.support[i]
            size = self.count[i]
            new = old ^ move
            if size <= 3:
                self._change(old, size, -1)
            self.support[i] = new
            self.count[i] = size + delta
            if size + delta <= 3:
                self._change(new, size + delta, 1)

    def score(self, bit):
        return (self.partners[bit] & self.legal).bit_count(), self.pressure[bit]


def ranking(state, legal, maximizing, kind, rules, inc=None):
    """Compute H1 and H2 together, or defer H2 until H1 ties are known."""
    moves = list(bits(legal))
    if inc:
        return sorted(moves, key=inc.score, reverse=maximizing)
    partners = dict.fromkeys(moves, 0)
    pressure = partners.copy()
    for rule in rules:
        s = state & rule
        size = s.bit_count()
        if size == 2 and s & legal == s:
            a = s & -s
            b = s ^ a
            partners[a] |= b
            partners[b] |= a
        elif size == 3 and kind == "H3":
            for b in bits(s & legal):
                pressure[b] += 1
    primary = {b: partners[b].bit_count() for b in moves}
    if kind == "H1":
        return sorted(moves, key=primary.get, reverse=maximizing)
    if kind == "lazy":
        groups = {}
        for b in moves:
            score = primary[b]
            groups[score] = groups.get(score, 0) | b
        tied = sum(g for g in groups.values() if g & (g - 1))
        if tied:
            for rule in rules:
                if rule & tied and (state & rule).bit_count() == 3:
                    for b in bits(rule & tied):
                        pressure[b] += 1
    return sorted(moves, key=lambda b: (primary[b], pressure[b]), reverse=maximizing)
