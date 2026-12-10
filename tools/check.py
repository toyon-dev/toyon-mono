"""Check that accented letters follow their base letter.

    build/env/bin/python tools/check.py            against the fonts on main
    build/env/bin/python tools/check.py HEAD~3     against the fonts at another commit

Reads the built fonts in fonts/, Hack's in build/hack and DejaVu's in build/ref, and for each
weight says three things:

  1. for every accented form of a letter picked "dv", how far it is from DejaVu's glyph, as a
     share of ink (tools/ink.py), before and after. Two numbers after: the whole glyph, and the
     letter alone, which is the glyph up to the top of its base. The whole glyph keeps a few
     per cent where the accent sits at Hack's height and not DejaVu's. The letter alone must be
     no further from DejaVu's than the plain letter is, which is not always nothing: the e has
     its bar lifted;
  2. how many characters are still Hack's drawing where it differs from DejaVu's by 5% of the
     ink or more, before and after;
  3. whether the ASCII glyphs are the outlines they were, point for point.

Exits 1 when a letter does not follow its base or an ASCII glyph changed.
"""

import io
import pathlib
import subprocess
import sys

import forge
import hint
import ink

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIMIT = 0.05              # a drawing this far from another, in share of ink, is a different drawing
SLACK = 0.005             # how much further from DejaVu's a letter under an accent may be than the plain letter
STROKED = "ĳłŧ"   # the ij and the l and t with a stroke: DejaVu's whole, and no plain letter to hold them to


def upto(rows, top):
    return {y: row for y, row in rows.items() if y <= top}


def top_of(rows):
    return max(y for y, row in rows.items() if row)


def weight(style, ref):
    then = ink.Face(io.BytesIO(subprocess.run(["git", "show", f"{ref}:fonts/ToyonMono-{style}.ttf"], cwd=ROOT, check=True,
                                              capture_output=True).stdout))
    now = ink.Face(ROOT / "fonts" / f"ToyonMono-{style}.ttf")
    hack = ink.Face(ROOT / "build" / "hack" / "build" / "ttf" / f"Hack-{style}.ttf")
    dejavu = ink.Face(forge.REF / forge.WEIGHTS[style]["dejavu"])
    xh = now.tt["OS/2"].sxHeight
    picked = {ch for ch, face in forge.picks().items() if face == "dv" and len(ch) == 1 and ch.isalnum()}
    failed = []

    print(f"{style}\n  share of ink that differs from DejaVu's glyph, per cent: before, after, and after for the letter alone")
    by_base = {}
    for code in sorted(now.cmap):
        base = forge.base_of(chr(code))
        if base != chr(code) and base in picked and code in dejavu.cmap:
            by_base.setdefault(base, []).append(code)
    worst_then, worst_now, worst_letter = 0, 0, 0
    for base, codes in sorted(by_base.items()):
        plain = ink.differ(now.spans(ord(base)), dejavu.spans(ord(base)))
        top = xh if base in forge.DOTTED else top_of(dejavu.spans(ord(base)))    # an accent takes the tittle's place
        cells = []
        for code in codes:
            before = ink.differ(then.spans(code), dejavu.spans(code))
            after = ink.differ(now.spans(code), dejavu.spans(code))
            letter = ink.differ(upto(now.spans(code), top), upto(dejavu.spans(code), top))
            worst_then, worst_now, worst_letter = max(worst_then, before), max(worst_now, after), max(worst_letter, letter)
            ok = after < LIMIT if chr(code) in STROKED else letter <= plain + SLACK
            if not ok:
                failed.append(f"{chr(code)} does not follow {base}")
            cells.append(f"{chr(code)} {before * 100:.0f} {after * 100:.0f} {letter * 100:.0f}{'' if ok else ' FAIL'}")
        print(f"    {base} (plain letter {plain * 100:.0f}): " + ", ".join(cells))
    print(f"  {sum(len(c) for c in by_base.values())} accented forms; the furthest from DejaVu's was {worst_then * 100:.0f}% before, "
          f"is {worst_now * 100:.0f}% now, and {worst_letter * 100:.0f}% for the letter alone")

    def hacks(face):
        return sum(1 for code in face.cmap if code in hack.cmap and code in dejavu.cmap
                   and ink.differ(face.spans(code), hack.spans(code)) <= 0.001
                   and ink.differ(face.spans(code), dejavu.spans(code)) >= LIMIT)
    print(f"  characters that are Hack's drawing and differ from DejaVu's: {hacks(then)} before, {hacks(now)} now, of {len(now.cmap)}")

    changed = [chr(code) for code in range(32, 127)
               if hint.outline(then.tt["glyf"][then.cmap[code]]) != hint.outline(now.tt["glyf"][now.cmap[code]])     # the drawing; instructions may differ
               or then.tt["hmtx"][then.cmap[code]] != now.tt["hmtx"][now.cmap[code]]]
    print(f"  ASCII glyphs changed since {ref}: {' '.join(changed) or 'none'}")
    return failed + [f"{ch} changed" for ch in changed]


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else "main"
    failed = [f"{style}: {what}" for style in forge.WEIGHTS for what in weight(style, ref)]
    for line in failed:
        print("FAILED", line)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
