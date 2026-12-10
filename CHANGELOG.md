# Changelog

## 1.1.0

The TTFs are hinted, for Windows.

Windows draws small text on whole pixels. A font without hints looks uneven there at 9 to 14 px:
a stroke that falls between two rows of pixels is drawn grey across both. `ToyonMono-Regular.ttf`
and `ToyonMono-Bold.ttf` now carry TrueType hints made with ttfautohint and Hack's settings.

- The operators stay on one line when hinted. `+ = < > *` are placed on the row the hinter gave
  the hyphen, so a hyphen still meets the tip of a chevron.
- `( ) [ ] { } | / \` begin and end on the same rows of pixels.
- The outlines are the same as in 1.0.0, point for point. On macOS nothing changes, since it
  ignores hints.
- The woff2 files are not hinted, to keep them at 64 KB each. Hinted they would be 106 KB.

Known limits:

- There are two weights, Regular and Bold, and none between them.
- There is no italic.
- In a browser on Windows, small text set in the woff2 files is softer than the installed font.
- The operators are held to the line up to 34 px. Above that a sign may sit a pixel off it.
- At a few sizes the equals sign or the brackets sit half a pixel off the line, where their
  height in pixels is odd and the other's is even.

## 1.0.0

The first release.

Toyon Mono is the monospaced font of the [Toyon](https://toyon.dev) app. It is built from
[Hack](https://github.com/source-foundry/Hack), which is DejaVu Sans Mono with some glyphs
redrawn for code. Toyon Mono puts most of the redrawn letters back to DejaVu's drawing and draws
its own operators, brackets and punctuation.

- `- + = * < >` sit on one line, so a hyphen meets the tip of a chevron.
- `( ) [ ] { } | / \` have one height and are centred on that line.
- `<=` and `>=` are ligatures drawn from the same chevron. `||` and `//` are drawn closer
  together. Each character keeps its cell.
- `0` has a slash that ends inside the ring. `i j` have round dots.

The [readme](https://github.com/toyon-dev/toyon-mono#readme) lists every difference from Hack.
The font has a page with a tester at [toyon.dev/mono](https://toyon.dev/mono).

`toyon-mono.zip` holds:

- `ttf/ToyonMono-Regular.ttf` and `ttf/ToyonMono-Bold.ttf`: install these on your machine.
- `woff2/toyon-mono-regular.woff2` and `woff2/toyon-mono-bold.woff2`: serve these on the web.
- `LICENSE.md`: the Toyon changes are MIT. The notices of Hack, DejaVu and Bitstream Vera are
  in the same file.

Known limits:

- There are two weights, Regular and Bold, and none between them.
- There is no italic.
- The fonts are not hinted. They are built for macOS and browsers. Small text on a
  standard-density Windows screen may look uneven.
