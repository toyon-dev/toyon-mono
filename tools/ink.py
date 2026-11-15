"""Measure how far two drawings of a character differ, as a share of ink.

A glyph's outline is cut by level lines, STEP font units apart, and on each line the filled
spans are found by the non-zero winding rule. The difference between two glyphs is the length
of line that is ink in one and not in the other, over the length that is ink in either. Outlines
only: hinting plays no part. No dependency beyond fontTools, so it runs in build/env.
"""

import math

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

STEP = 8                  # font units between the level lines: 256 lines to the em
BASE = 4                  # and where they sit: at 4, 12, 20 and so on, either side of the baseline


class Flatten(BasePen):
    """The outline as closed polylines."""

    def __init__(self, glyphset, steps=12):
        super().__init__(glyphset)
        self.paths, self.steps = [], steps

    def _moveTo(self, p):
        self.paths.append([p])

    def _lineTo(self, p):
        self.paths[-1].append(p)

    def _curveToOne(self, b, c, d):
        a = self.paths[-1][-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.paths[-1].append((u * u * u * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t * t * t * d[0],
                                   u * u * u * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t * t * t * d[1]))

    def _qCurveToOne(self, b, c):
        a = self.paths[-1][-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.paths[-1].append((u * u * a[0] + 2 * u * t * b[0] + t * t * c[0], u * u * a[1] + 2 * u * t * b[1] + t * t * c[1]))


def spans(paths):
    """The filled spans on each level line: {line: [(x0, x1), ...]}, sorted and disjoint."""
    rows = {}
    for path in paths:
        for (x0, y0), (x1, y1) in zip(path, path[1:] + path[:1]):
            if y0 == y1:
                continue
            lo, hi, turn = (y0, y1, 1) if y0 < y1 else (y1, y0, -1)
            y = BASE + math.ceil((lo - BASE) / STEP) * STEP             # the first line at or above lo
            while y < hi:                                               # lo counts and hi does not, so a corner on a line is crossed once
                rows.setdefault(y, []).append((x0 + (x1 - x0) * (y - y0) / (y1 - y0), turn))
                y += STEP
    out = {}
    for y, hits in rows.items():
        hits.sort()
        wind, start, row = 0, None, []
        for x, turn in hits:
            before, wind = wind, wind + turn
            if before == 0 and wind != 0:
                start = x
            elif before != 0 and wind == 0 and x > start:
                if row and start <= row[-1][1]:
                    row[-1] = (row[-1][0], x)
                else:
                    row.append((start, x))
        out[y] = row
    return out


def length(row):
    return sum(b - a for a, b in row)


def both(a, b):
    """The length two rows of spans share."""
    total, i, j = 0, 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if hi > lo:
            total += hi - lo
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return total


def differ(a, b):
    """The share of ink that differs between two sets of spans: what is in one and not the other,
    over what is in either. 0 for the same drawing, 1 for two that never touch."""
    one = sum(length(r) for r in a.values())
    two = sum(length(r) for r in b.values())
    shared = sum(both(a[y], b[y]) for y in a.keys() & b.keys())
    either = one + two - shared
    return (either - shared) / either if either else 0.0


class Face:
    def __init__(self, path):
        self.tt = TTFont(path)
        self.cmap = self.tt.getBestCmap()
        self.glyphs = self.tt.getGlyphSet()
        self._spans = {}

    def paths(self, name):
        pen = Flatten(self.glyphs)
        self.glyphs[name].draw(pen)
        return pen.paths

    def spans(self, code):
        """The spans of the character `code`, or None when the face has no such character."""
        if code not in self.cmap:
            return None
        if code not in self._spans:
            self._spans[code] = spans(self.paths(self.cmap[code]))
        return self._spans[code]
