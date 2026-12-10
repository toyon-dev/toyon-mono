"""Hint Toyon Mono's desktop TTFs, for Windows.

macOS, and browsers on it, draw a font's outlines as they are and ignore TrueType instructions.
Windows runs them, and without any a face at 9 to 14 px on a standard-density screen is uneven:
a stroke that falls between two rows of pixels is drawn grey across both. Hack answers that with
ttfautohint, and so does this, with Hack's flags (build/hack/build-ttf.sh). The woff2 files are
not hinted: the app and the site serve them, and hints would add two thirds to each.

ttfautohint knows letters. It does not know that this font has an operator line: left alone it
places each glyph by its own edges, so at 16 px the plus lands a pixel above the hyphen, at 12 the
brackets sit a pixel low around it, and at 17 the bracket is a pixel deeper than the brace. So
each weight is hinted twice: once plain, to learn where the hinter puts the hyphen and everything
else, and once more with control instructions written from that reading, which move the other
operators and the enclosures back to where the hyphen now is. The instructions are kept beside
the build, build/hack-work/ToyonMono-<weight>-TA.txt.

They are the kind Hack's own control files use: a shift for some of a glyph's points at one
size, in eighths of a pixel and at most one. What they hold, at every size ttfautohint hints:

  - the hyphen is the line: it stays where the hinter put it, and so do the dashes;
  - the chevrons, the cross, the asterisk and the <= >= signs are taken from the hinter whole
    (it found one edge in them, the flat top of the asterisk) and move with the line as the
    outlines they are, by eighths, so a hyphen still meets a chevron's tip;
  - the plus has its arm on the hyphen's row and ends its upright on whole pixels, the same
    reach above the arm as below; the minus and the division sign's bar are on that row too;
  - the equals keeps each bar a whole number of pixels from where the hinter put it, the pair
    about the line;
  - the nine enclosures begin and end on the same two rows, chosen to keep the span's height and
    its middle on the line as well as whole pixels allow; the brace's point follows the line.

Two limits shape them. A shift only takes on a point the hinter placed itself; the rest follow
by interpolation, so the instructions name those points and no others (FreeType says which they
are). And FreeType stops a glyph's program after about ten loops a point, and each shift at each
size is one loop at every size, so a glyph can carry only so many (BUDGET): when a glyph needs
more, the largest sizes go without, where a pixel is smallest. The build says up to which size
every glyph is held.

Then it checks the result: that every point the instructions moved is where they meant it, that
no glyph's program is cut short, and that hinting moved no outline (same_outlines): every
glyph's points, flags and contours must be what fontmake wrote, and only the tables that carry
instructions may differ.

Hack's control files (build/hack/postbuild_processing/tt-hinting) address points by number in
Hack's outlines. Of the glyphs they name, the number sign, percent, plus, exclamation mark and
zero are redrawn here or DejaVu's, so those lines do not apply. The Bold's eight is still Hack's
in every point its lines name; see HACKS.
"""

import ctypes
import datetime
import io
import math
import pathlib

import freetype
from fontTools.ttLib import TTFont
from ttfautohint import StemWidthMode, ttfautohint

# Hack's flags, from build/hack/build-ttf.sh:
#     -l 6 -r 50 -x 10 -H 181 -D latn -f latn -w G -W -t -X "" -I -m Hack-Regular-TA.txt
# -w G is the old spelling of the stem width modes below, and -X "" is the default. Two are left
# out: -I, which writes the flags into the version string, where tools/release.sh expects the
# version alone, and -t, which adds a TTFA table that only ttfautohint reads.
OPTIONS = dict(
    hinting_range_min=6,                                    # -l
    hinting_range_max=50,                                   # -r
    increase_x_height=10,                                   # -x
    default_script="latn",                                  # -D
    fallback_script="latn",                                 # -f
    windows_compatibility=True,                             # -W
    gray_stem_width_mode=StemWidthMode.QUANTIZED,           # -w G: strong stems for GDI ClearType alone
    gdi_cleartype_stem_width_mode=StemWidthMode.STRONG,
    dw_cleartype_stem_width_mode=StemWidthMode.QUANTIZED,
    no_info=True,
)
STEM = {"Regular": 181, "Bold": 260}                        # -H, Hack's per weight
SIZES = range(6, 51)                                        # -l to -r: the sizes that get their own hints
HINT_TABLES = {"fpgm", "prep", "cvt ", "gasp", "glyf", "loca", "head", "maxp"}   # what hinting may change

# The glyphs the control instructions move, by what is kept of them.
OUTLINE = ["less", "greater", "multiply", "asterisk", "lessequal", "greaterequal", "less_equal.liga", "greater_equal.liga"]
ROW = ["minus", "endash", "emdash", "divide"]      # a bar of the hyphen's stroke: as hinted, moved onto the hyphen's own row
WHOLE = ["notequal", "asciitilde"]                 # as hinted, moved by whole pixels
ENCLOSURES = ["parenleft", "parenright", "bracketleft", "bracketright", "braceleft", "braceright", "bar", "slash", "backslash"]
BRACES = ["braceleft", "braceright"]
END = 300                 # font units from an enclosure's head or foot that move with it: the arm of a bracket, the hook of a brace
POINT = 150               # and either side of the line, the brace's point
OFF = 0.25                # what an end of the enclosures off a whole pixel costs, against a pixel squared of height or middle
NEAR = 0.1                # pixels: a point this near its place is left where the hinter put it
TOLERANCE = 0.25          # pixels: past this, an instruction did not do what it was written for


def budget(points):
    """How many shifts a glyph of so many points may carry. FreeType allows a glyph's program
    ten loops a point and fifty more (ttinterp.c, loopcall_counter_max) and the hinter's own
    code spends up to one a point and a few; found by trial, a bar of 4 points runs with 122
    shifts and a brace of 44 with 486. This stays a tenth under."""
    return 9 * points + 60


EPOCH = datetime.datetime(1904, 1, 1, tzinfo=datetime.timezone.utc)
TOUCHED = 0x10            # FT_CURVE_TAG_TOUCH_Y: the interpreter's mark on a point an instruction moved vertically

# Hack's own control instructions that still apply, by weight: Hack-Bold-TA.txt's two lines for
# the eight, with the glyph under the name this build gives it. They open its upper counter by
# half a pixel at 12 to 14 px, and with them the eight is hinted point for point as Hack's is.
HACKS = {
    "Bold": ["eight touch 41-43 y 0.25 @ 12-14", "eight touch 34, 35, 48 y -0.25 @ 12-14"],
}


def autohint(data, style, control=None):
    """The font with ttfautohint's instructions. The outlines' own time stamp is kept, so the
    same outlines give the same file."""
    modified = TTFont(io.BytesIO(data))["head"].modified
    return ttfautohint(in_buffer=data, control_file=str(control) if control else None, fallback_stem_width=STEM[style],
                       epoch=int(EPOCH.timestamp()) + modified, **OPTIONS)


class Raster:
    """A font as FreeType's TrueType interpreter leaves it: where each point of a glyph ends up,
    in pixels above the baseline, at a size, and which of them an instruction placed. The
    interpreter is set to version 40, which moves points as DirectWrite does. Unhinted, the same
    reading gives the outline scaled."""

    def __init__(self, data, hinted=True):
        version = ctypes.c_uint(40)
        freetype.FT_Property_Set(freetype.get_handle(), b"truetype", b"interpreter-version", ctypes.byref(version))
        self.face = freetype.Face(io.BytesIO(data))
        self.flags = freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_AUTOHINT | (0 if hinted else freetype.FT_LOAD_NO_HINTING)
        self.ids = {name: i for i, name in enumerate(TTFont(io.BytesIO(data)).getGlyphOrder())}
        self.read = {}

    def load(self, name, ppem):
        if (name, ppem) not in self.read:
            self.face.set_pixel_sizes(ppem, ppem)
            self.face.load_glyph(self.ids[name], self.flags)
            glyph = self.face.glyph.outline
            self.read[name, ppem] = ([y / 64 for _, y in glyph.points], [bool(tag & TOUCHED) for tag in glyph.tags])
        return self.read[name, ppem]

    def ys(self, name, ppem):
        return self.load(name, ppem)[0]

    def touched(self, name, ppem):
        return self.load(name, ppem)[1]

    def runs(self, name, ppem):
        """Whether the glyph's program runs to its end. FreeType draws a glyph whose program it
        stopped, half moved; asked to be pedantic it refuses instead."""
        self.face.set_pixel_sizes(ppem, ppem)
        try:
            self.face.load_glyph(self.ids[name], self.flags | freetype.FT_LOAD_PEDANTIC)
        except freetype.FT_Exception:
            return False
        return True


def middle(ys):
    return (min(ys) + max(ys)) / 2


def whole(want, have, toward=None):
    """The whole number of pixels that takes `have` nearest to `want`. Of two equally near, the
    one that leaves it nearer `toward`, or else the smaller move."""
    d = want - have
    lo = math.floor(d)
    if abs(d - lo - 0.5) > 1 / 32:
        return lo if d - lo < 0.5 else lo + 1
    if toward is None:
        return min(lo, lo + 1, key=abs)
    return min(lo, lo + 1, key=lambda n: abs(have + n - toward))


def field(bands):
    """A shift for every height of a glyph, from the shifts of some bands of it: [(low, high,
    shift)], heights in font units. Level inside a band and past the outermost, and a straight
    run from one band to the next."""
    bands = sorted(bands)

    def at(y):
        if y <= bands[0][1]:
            return bands[0][2]
        for (_, top, below), (bottom, high, above) in zip(bands, bands[1:]):
            if y < bottom:
                return below + (above - below) * (y - top) / (bottom - top)
            if y <= high:
                return above
        return bands[-1][2]
    return at


def span(units, ys, low, high):
    """The lowest and highest of a glyph's points, of those between two heights in font units."""
    inside = [y for u, y in zip(units, ys) if u is not None and low <= u <= high]
    return min(inside), max(inside)


class Line:
    """One weight at one size: where the hinter put the hyphen, and from that where every other
    glyph of the line belongs."""

    def __init__(self, font, orig, plain, ppem):
        self.glyf, self.orig, self.plain, self.ppem = font["glyf"], orig, plain, ppem
        hyphen = [y for _, y in self.glyf["hyphen"].coordinates]
        self.line = middle(hyphen)                                       # the operator line, in font units
        self.stroke = (max(hyphen) - min(hyphen)) / 2 + 8                # half the hyphen's stroke and a little
        self.at = middle(plain.ys("hyphen", ppem))                       # the line in pixels, as hinted
        self.bias = self.at - middle(orig.ys("hyphen", ppem))            # and how far the hinter moved it
        self.ends = None

    def units(self, name):
        return [y for _, y in self.glyf[name].coordinates]

    def moved(self, name, low=-1e9, high=1e9, toward=None):
        """How many whole pixels a hinted stroke is from its place on the line. The stroke is the
        points between two heights that the hinter placed itself."""
        units, was, now = self.units(name), self.orig.ys(name, self.ppem), self.plain.ys(name, self.ppem)
        units = [u if t else None for u, t in zip(units, self.plain.touched(name, self.ppem))]
        return whole(middle(span(units, was, low, high)) + self.bias, middle(span(units, now, low, high)), toward)

    def enclosure_ends(self):
        """The two rows all nine enclosures begin and end on: the pair that keeps the span's
        middle on the line and its height best. Whole pixels where they can be had. An end can be
        moved a pixel at most, so the rows are looked for within a pixel of every foot and every
        head, and where the hinter left an end further off than that, the furthest it can be
        brought is a row too, at a price (OFF)."""
        if self.ends is None:
            was = self.orig.ys("bracketleft", self.ppem)
            centre, height = middle(was) + self.bias, max(was) - min(was)
            now = [self.plain.ys(name, self.ppem) for name in ENCLOSURES if name in self.glyf.keys()]
            feet, heads = [min(ys) for ys in now], [max(ys) for ys in now]

            def rows(ends):
                low, high = max(ends) - 1, min(ends) + 1
                return list(range(math.ceil(low), math.floor(high) + 1)) + [math.ceil(low * 8) / 8, math.floor(high * 8) / 8]

            def cost(foot, head):
                off = OFF * sum(1 for end in (foot, head) if end != round(end))
                return round(((foot + head) / 2 - centre) ** 2 + (head - foot - height) ** 2 + off, 3)
            self.ends = min(((foot, head) for foot in rows(feet) for head in rows(heads)),
                            key=lambda e: (cost(*e), abs(e[0] - min(was)) + abs(e[1] - max(was))))
        return self.ends

    def wanted(self, name):
        """Where each point of a glyph belongs, in pixels."""
        units, was, now = self.units(name), self.orig.ys(name, self.ppem), self.plain.ys(name, self.ppem)
        line, stroke = self.line, self.stroke
        if name in OUTLINE:
            return [y + self.bias for y in was]
        if name in ROW:
            # the hinter rounds a stroke to one thickness wherever it is, so on the hyphen's row it is the hyphen
            n = self.at - middle(span(units, now, line - stroke, line + stroke))
            return [y + n for y in now]
        if name in WHOLE:
            n = self.moved(name)
            return [y + n for y in now]
        if name == "equal":
            lower, upper = self.moved(name, high=line, toward=self.at), self.moved(name, low=line, toward=self.at)
            return [y + (upper if u > line else lower) for u, y in zip(units, now)]
        if name == "plus":
            arm, unit = self.at, self.ppem / 2048
            n = arm - middle(span(units, now, line - stroke, line + stroke))
            # the upright's ends on whole pixels, a half going toward the arm, so the reach above matches the reach below
            top = math.ceil(arm + (max(units) - line) * unit - 0.5)
            bottom = math.floor(arm - (line - min(units)) * unit + 0.5)
            shift = field([(min(units), min(units), bottom - min(now)), (line - stroke, line + stroke, n), (max(units), max(units), top - max(now))])
            return [y + shift(u) for u, y in zip(units, now)]
        if name in ENCLOSURES:
            foot, head = self.enclosure_ends()
            bands = [(min(units), min(units) + END, foot - min(now)), (max(units) - END, max(units), head - max(now))]
            if name in BRACES:
                bands.append((line - POINT, line + POINT, self.moved(name, line - POINT, line + POINT)))
            shift = field(bands)
            return [y + shift(u) for u, y in zip(units, now)]
        raise KeyError(name)


def numbers(values):
    """1, 2, 3, 7 as "1-3, 7"."""
    out, values = [], sorted(values)
    start = prev = values[0]
    for v in values[1:] + [None]:
        if v != prev + 1:
            out.append(str(start) if start == prev else f"{start}-{prev}")
            start = v
        prev = v
    return ", ".join(out)


def instructions(font, orig, plain, names):
    """The control instructions as lines of text; where they mean each point they move to end
    up, {(glyph, size): {point: pixels}}; and the largest size each glyph is held at."""
    glyf = font["glyf"]
    text = [f"{name} nodir 0-{len(glyf[name].coordinates) - 1}" for name in names if name in OUTLINE]
    lines = {size: Line(font, orig, plain, size) for size in SIZES}
    wanted, held, shifts = {}, {}, {}
    for name in names:
        ends = glyf[name].endPtsOfContours
        firsts = [0] + [end + 1 for end in ends[:-1]]
        spent, held[name] = 0, SIZES[-1]
        for size in SIZES:
            want, touched = lines[size].wanted(name), plain.touched(name, size)
            now = plain.ys(name, size) if name not in OUTLINE else orig.ys(name, size)     # an outline taken from the hinter is where it was drawn
            # a point the hinter placed stays put unless told; the rest follow the nearest that moved, so an
            # outline the hinter left alone moves whole when one point of each contour does
            points = [i for i, t in enumerate(touched) if t] if name not in OUTLINE else firsts
            moves = {i: max(-8, min(8, round((want[i] - now[i]) * 8))) for i in points if abs(want[i] - now[i]) > NEAR or name in OUTLINE}
            moves = {i: eighths for i, eighths in moves.items() if eighths}
            if spent + len(moves) > budget(len(glyf[name].coordinates)):
                held[name] = size - 1
                break
            spent += len(moves)
            wanted[name, size] = {i: want[i] for i in (points if name not in OUTLINE else range(len(want)))}
            for i, eighths in moves.items():
                shifts.setdefault((name, eighths, size), []).append(i)
    merged = {}
    for (name, eighths, size), points in shifts.items():
        merged.setdefault((name, eighths, tuple(points)), []).append(size)
    text += [f"{name} touch {numbers(points)} y {eighths / 8:g} @ {numbers(sizes)}"
             for (name, eighths, points), sizes in sorted(merged.items(), key=lambda kv: (names.index(kv[0][0]), kv[1], kv[0][1]))]
    return text, wanted, held


def same_outlines(before, after):
    """What hinting changed that it should not have, as a list of lines: empty when every glyph
    is the outline it was and nothing but the instructions differs."""
    a, b = TTFont(io.BytesIO(before)), TTFont(io.BytesIO(after))
    wrong = []
    if a.getGlyphOrder() != b.getGlyphOrder():
        return ["the glyph order changed"]
    for name in a.getGlyphOrder():
        if outline(a["glyf"][name]) != outline(b["glyf"][name]):
            wrong.append(f"the outline of {name} changed")
        if a["hmtx"][name] != b["hmtx"][name]:
            wrong.append(f"the metrics of {name} changed")
    for tag in sorted(set(a.keys()) | set(b.keys())):
        if tag in HINT_TABLES or tag == "GlyphOrder":
            continue
        if tag not in a or tag not in b:
            wrong.append(f"the table {tag} was {'added' if tag in b else 'removed'}")
        elif a.getTableData(tag) != b.getTableData(tag):
            wrong.append(f"the table {tag} changed")
    return wrong


def outline(glyph):
    """A glyph's drawing without its instructions: contours, points and their flags, or the
    parts of a composite."""
    if glyph.numberOfContours == 0:
        return ()
    if glyph.isComposite():
        return tuple((c.glyphName, c.x, c.y, getattr(c, "transform", None)) for c in glyph.components)
    return (list(glyph.endPtsOfContours), list(glyph.coordinates), list(glyph.flags))


def hint(source, target, style, work):
    """Write `target`, the font at `source` hinted. Returns a line saying what was done."""
    data = pathlib.Path(source).read_bytes()
    font = TTFont(io.BytesIO(data))
    names = [n for n in ["plus", "equal"] + OUTLINE + ROW + WHOLE + ENCLOSURES if n in font["glyf"].keys()]
    kept = HACKS.get(style, [])
    text, wanted, held = instructions(font, Raster(data, hinted=False), Raster(autohint(data, style)), names)
    control = pathlib.Path(work) / f"ToyonMono-{style}-TA.txt"
    control.write_text("\n".join(
        [f"# Toyon Mono {style}: control instructions for ttfautohint. Written by tools/hint.py; do not edit."]
        + (["# Hack's own, for a glyph that is still Hack's outline:"] + kept if kept else [])
        + ["# The operators and enclosures, held to the line the hinter put the hyphen on:"] + text) + "\n")
    hinted = autohint(data, style, control)
    wrong = same_outlines(data, hinted)
    if wrong:
        raise SystemExit(f"hint: {style}: hinting changed what it must not: " + "; ".join(wrong[:8]))
    final = Raster(hinted)
    cut = [f"{name} at {size} px" for name in font.getGlyphOrder() for size in (SIZES if name in names else (12,)) if not final.runs(name, size)]
    if cut:
        raise SystemExit(f"hint: {style}: FreeType stops the program of {', '.join(cut[:8])}; see budget() in tools/hint.py")
    off = max((abs(final.ys(name, size)[i] - want), name, size) for (name, size), points in wanted.items() for i, want in points.items())
    if off[0] > TOLERANCE:
        raise SystemExit(f"hint: {style}: {off[1]} is {off[0]:.2f} px from its place on the line at {off[2]} px; see {control}")
    pathlib.Path(target).write_bytes(hinted)
    short = {name: size for name, size in held.items() if size < SIZES[-1]}
    return (f"hinted; {len(text)} instructions hold the operator line"
            + (f" to {min(short.values())} px at least ({', '.join(f'{n} to {s}' for n, s in sorted(short.items(), key=lambda kv: kv[1]))},"
               f" the rest to {SIZES[-1]})" if short else f" at every size to {SIZES[-1]} px")
            + f", nothing further than {off[0]:.2f} px from its place")
