"""Proof the hinting without a Windows machine.

    build/env/bin/python tools/proof.py            both weights
    build/env/bin/python tools/proof.py Bold       one weight

macOS ignores TrueType hints, so the hinted fonts cannot be judged by installing them here.
FreeType can run them: its TrueType interpreter executes the same instructions Windows does.
For each weight this renders three fonts at the sizes where hinting matters, SIZES pixels per
em, once in grayscale and once in black and white:

    unhinted    the outlines as fontmake wrote them, build/hack-work/ttf
    hinted      fonts/, the same outlines with ttfautohint's instructions
    Hack        Hack's own hinted TTF, build/hack/build/ttf: the family's answer, for scale

and writes build/proof/hinting-<weight>.png, every pixel drawn ZOOM times over. Each glyph is
set in a whole number of pixels per cell, as a terminal sets it. The grayscale is the
interpreter's version 40, which hints as DirectWrite does: along the vertical only.

It also prints what the sheet shows, measured on the hinted outlines, in pixels: where each
operator's middle falls, where each enclosure begins and ends, and how tall each dot is.
Those are the things this font is about, and a hinter that moves them apart has cost more
than it gave.
"""

import ctypes
import pathlib
import sys

import freetype
import uharfbuzz as hb
from PIL import Image, ImageDraw, ImageFont

import forge

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "proof"
SIZES = (9, 10, 11, 12, 13, 14, 16)
ZOOM = 3
LINES = [
    "for (i = 0; i <= n - 1; i++) { a[i] = f(x) || -1; }",
    "- + = * < > <= >= => -> <- != || // ()[]{} |/\\ _ ~",
    "cfgijklrt Q 0 1 3 BEFHN e toyon çéıł . : ; ! ? \" '",
]
LINE_OF = "-\u2212+=<>*"       # the second is the true minus; the asterisk is last
ENCLOSURES = "()[]{}|/\\"
INTERPRETER = 40          # FreeType's "minimal" ClearType mode: instructions move points vertically only


def fonts(style):
    return [
        ("unhinted", forge.WORK / "ttf" / f"ToyonMono-{style}.ttf", False),
        ("hinted", forge.OUT / f"ToyonMono-{style}.ttf", True),
        ("Hack", forge.HACK / "build" / "ttf" / f"Hack-{style}.ttf", True),
    ]


class Face:
    def __init__(self, path, hinted):
        data = pathlib.Path(path).read_bytes()
        self.ft = freetype.Face(str(path))
        self.hb = hb.Font(hb.Face(data))
        self.hinted = hinted
        self.upem = self.ft.units_per_EM
        self.cell = self.ft.get_advance(self.ft.get_char_index("n"), freetype.FT_LOAD_NO_SCALE)

    def load(self, gid, ppem, mono):
        self.ft.set_pixel_sizes(ppem, ppem)
        flags = freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_AUTOHINT
        flags |= freetype.FT_LOAD_TARGET_MONO if mono else freetype.FT_LOAD_TARGET_NORMAL
        if not self.hinted:
            flags |= freetype.FT_LOAD_NO_HINTING
        self.ft.load_glyph(gid, flags)
        return self.ft.glyph

    def shape(self, text):
        """The glyphs of a line and where each sits, in font units: (glyph, x)."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf)
        pen, out = 0, []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((info.codepoint, pen + pos.x_offset))
            pen += pos.x_advance
        return out, pen

    def line(self, text, ppem, mono):
        """One line of text as rows of ink, 0 to 255, in a whole number of pixels per cell."""
        cell = round(self.cell * ppem / self.upem)
        up, down = -(-1901 * ppem // 2048) + 1, -(-483 * ppem // 2048) + 1
        glyphs, advance = self.shape(text)
        width, height = cell * round(advance / self.cell) + 2, up + down
        rows = [bytearray(width) for _ in range(height)]
        for gid, x in glyphs:
            # the cell's origin on a whole pixel; what is left over (a kern inside the cell) moves the outline
            at = (x // self.cell) * cell + (x % self.cell) * ppem / self.upem
            left = int(at)
            slot = self.load(gid, ppem, mono)
            if mono:
                left = round(at)
            else:
                freetype.FT_Outline_Translate(ctypes.byref(slot.outline._FT_Outline), round((at - left) * 64), 0)
            slot.render(freetype.FT_RENDER_MODE_MONO if mono else freetype.FT_RENDER_MODE_NORMAL)
            bitmap = slot.bitmap
            buffer, pitch = bitmap.buffer, bitmap.pitch
            for r in range(bitmap.rows):
                y = up - slot.bitmap_top + r
                if not 0 <= y < height:
                    continue
                for c in range(bitmap.width):
                    v = (255 if buffer[r * pitch + c // 8] & (0x80 >> (c % 8)) else 0) if mono else buffer[r * pitch + c]
                    px = 1 + left + slot.bitmap_left + c
                    if v and 0 <= px < width:
                        rows[y][px] = max(rows[y][px], v)
        return rows

    def outline(self, ch, ppem):
        """A character's points after hinting, in pixels, one list per contour."""
        slot = self.load(self.ft.get_char_index(ch), ppem, False)
        points, out, start = slot.outline.points, [], 0
        for end in slot.outline.contours:
            out.append([(x / 64, y / 64) for x, y in points[start:end + 1]])
            start = end + 1
        return out


def box(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def middle(face, ch, ppem):
    """Where an operator's middle falls: for a chevron its tip, the short cut at its point; for
    the plus its arm, read at the arm's end; for the rest the middle of the ink's box."""
    points = [p for contour in face.outline(ch, ppem) for p in contour]
    x0, y0, x1, y1 = box(points)
    if ch in "<>+":
        end = x1 if ch == ">" else x0
        ys = [y for x, y in points if abs(x - end) < 0.05]
        return (min(ys) + max(ys)) / 2
    return (y0 + y1) / 2


def dot(face, ch, ppem, lowest=True):
    """The height of a glyph's dot: its lowest contour, or its highest."""
    boxes = sorted((box(c) for c in face.outline(ch, ppem)), key=lambda b: b[1])
    b = boxes[0] if lowest else boxes[-1]
    return b[3] - b[1]


def measure(style):
    """What the sheet shows, as numbers."""
    faces = [(label, Face(path, hinted)) for label, path, hinted in fonts(style)]
    print(f"{style}\n  the operators' middles, pixels above the baseline, for {' '.join(LINE_OF)}; then how far apart the first six are."
          "\n  The asterisk is read by its box, whose middle the drawing has above the line")
    for ppem in SIZES:
        for label, face in faces:
            at = [middle(face, ch, ppem) for ch in LINE_OF]
            print(f"    {ppem:2} {label:9}" + " ".join(f"{v:5.2f}" for v in at) + f"   apart {max(at[:-1]) - min(at[:-1]):.2f}")
    print("  the enclosures ( ) [ ] { } | / \\: the lowest and highest foot, the lowest and highest head, how far apart they are,"
          "\n  and how far the span's middle is from the hyphen's")
    for ppem in SIZES:
        for label, face in faces:
            boxes = [box([p for c in face.outline(n, ppem) for p in c]) for n in ENCLOSURES]
            feet, heads = [b[1] for b in boxes], [b[3] for b in boxes]
            off = (min(feet) + max(heads)) / 2 - middle(face, "-", ppem)
            print(f"    {ppem:2} {label:9}feet {min(feet):6.2f} to {max(feet):6.2f}   heads {min(heads):6.2f} to {max(heads):6.2f}"
                  f"   apart {max(feet) - min(feet):.2f} and {max(heads) - min(heads):.2f}   middle {off:+.2f}")
    print("  the dots' heights, for . : ; i ! ?")
    for ppem in SIZES:
        for label, face in faces:
            sizes = [dot(face, ".", ppem), dot(face, ":", ppem, False), dot(face, ";", ppem, False),
                     dot(face, "i", ppem, False), dot(face, "!", ppem), dot(face, "?", ppem)]
            print(f"    {ppem:2} {label:9}" + " ".join(f"{v:5.2f}" for v in sizes))


def sheet(style):
    faces = [(label, Face(path, hinted)) for label, path, hinted in fonts(style)]
    margin, gap = 78, 14
    blocks, width = [], 0
    for ppem in SIZES:
        block = []
        for text in LINES:
            for label, face in faces:
                pair = [face.line(text, ppem, mono) for mono in (False, True)]
                block.append((label, pair))
                width = max(width, len(pair[0][0]))
        blocks.append((ppem, block))
    head = 20
    height = head + sum(gap + sum(len(pair[0]) for _, pair in block) + 4 * (len(LINES) - 1) for _, block in blocks) + gap
    full = margin + 2 * (width + gap)
    image = Image.new("L", (full, height), 255)
    pixels = image.load()
    labels, y = [], head
    for ppem, block in blocks:
        y += gap
        labels.append((2, y - 10, f"{ppem} px"))
        for i, (label, pair) in enumerate(block):
            if i and i % len(faces) == 0:
                y += 4
            labels.append((30, y + len(pair[0]) // 2 - 3, label))
            for column, rows in enumerate(pair):
                x0 = margin + column * (width + gap)
                for r, row in enumerate(rows):
                    for c, v in enumerate(row):
                        if v:
                            pixels[x0 + c, y + r] = 255 - v
            y += len(pair[0])
    image = image.resize((full * ZOOM, height * ZOOM), Image.NEAREST)
    draw = ImageDraw.Draw(image)
    small = ImageFont.truetype(str(forge.OUT / "ToyonMono-Regular.ttf"), 6 * ZOOM)
    large = ImageFont.truetype(str(forge.OUT / "ToyonMono-Bold.ttf"), 7 * ZOOM)
    draw.text((2 * ZOOM, 2 * ZOOM), f"Toyon Mono {style}: hinting proof", font=large, fill=0)
    for column, name in enumerate(("grayscale", "black and white")):
        draw.text(((margin + column * (width + gap)) * ZOOM, 12 * ZOOM), name, font=large, fill=0)
    for x, y, text in labels:
        draw.text((x * ZOOM, y * ZOOM), text, font=large if text.endswith(" px") else small, fill=0 if text.endswith(" px") else 90)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"hinting-{style.lower()}.png"
    image.save(path, optimize=True)
    return path


def main():
    version = ctypes.c_uint(INTERPRETER)
    freetype.FT_Property_Set(freetype.get_handle(), b"truetype", b"interpreter-version", ctypes.byref(version))
    for style in sys.argv[1:] or list(forge.WEIGHTS):
        measure(style)
        path = sheet(style)
        print(f"  {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
