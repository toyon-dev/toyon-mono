# Changelog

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
