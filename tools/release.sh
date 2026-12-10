#!/bin/sh
# Package the fonts in fonts/ for a GitHub release. Run after ./build.sh, or on a checkout of the
# commit being tagged: it packages fonts/ as it stands and builds nothing.
#
#     tools/release.sh
#
# Writes into dist/:
#
#     toyon-mono.zip        ttf/ToyonMono-Regular.ttf      ttf/ToyonMono-Bold.ttf
#                           woff2/toyon-mono-regular.woff2 woff2/toyon-mono-bold.woff2
#                           LICENSE.md
#     notes-<version>.md    the newest entry of CHANGELOG.md, for the release's body
#
# The zip's name carries no version on purpose, so that
# https://github.com/toyon-dev/toyon-mono/releases/latest/download/toyon-mono.zip is always the
# newest one. Every entry is stamped with the time the fonts were built (head.modified), not the
# time of packaging, so the same fonts give the same zip and the same sha256 on any checkout.
#
# Fails when the four fonts, VERSION in tools/forge.py, package.json and the newest entry of
# CHANGELOG.md do not name one version. VERSION is the source: the npm package is published from
# package.json, so a release cannot ship under two versions.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
PY=build/env/bin/python
FILES="fonts/ToyonMono-Regular.ttf fonts/ToyonMono-Bold.ttf fonts/toyon-mono-regular.woff2 fonts/toyon-mono-bold.woff2"

fail() {
    echo "release: $1" >&2
    exit 1
}

[ -x "$PY" ] || fail "no Python environment in build/env; run ./build.sh first"
for f in $FILES LICENSE.md CHANGELOG.md package.json; do
    [ -f "$f" ] || fail "$f is missing"
done

# The version every font carries, as the name table has it and as a tag has it, and the build
# time as touch takes it. Version 1.000 is 1.0.0: see VERSION in tools/forge.py.
FACTS=$("$PY" - $FILES <<'EOF'
import datetime
import json
import sys

sys.path.insert(0, "tools")
import forge
from fontTools.ttLib import TTFont

major, minor = forge.VERSION
want = "Version %d.%03d" % forge.VERSION
tag = f"{major}.{minor // 100}.{minor % 100}"
fonts = {path: TTFont(path) for path in sys.argv[1:]}
for path, font in fonts.items():
    have = font["name"].getDebugName(5)
    if have != want:
        sys.exit(f"release: {path} says {have}, tools/forge.py says {want}; run ./build.sh")
built = datetime.datetime(1904, 1, 1) + datetime.timedelta(seconds=fonts[sys.argv[1]]["head"].modified)
with open("package.json") as file:
    packaged = json.load(file).get("version")
if packaged != tag:
    sys.exit(f"release: package.json says {packaged}, tools/forge.py says {tag} ({want}); set \"version\" in package.json to {tag}")
print(want.split()[1], tag, built.strftime("%Y%m%d%H%M.%S"))
EOF
)
set -- $FACTS
NAMED=$1 VERSION=$2 STAMP=$3

LOGGED=$(sed -n 's/^## \([0-9][0-9.]*\).*/\1/p' CHANGELOG.md | head -1)
[ "$LOGGED" = "$VERSION" ] || fail "the fonts are $VERSION (Version $NAMED), the newest entry of CHANGELOG.md is ${LOGGED:-missing}"

STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/ttf" "$STAGE/woff2" dist
cp fonts/ToyonMono-Regular.ttf fonts/ToyonMono-Bold.ttf "$STAGE/ttf/"
cp fonts/toyon-mono-regular.woff2 fonts/toyon-mono-bold.woff2 "$STAGE/woff2/"
cp LICENSE.md "$STAGE/"
ENTRIES="ttf/ToyonMono-Regular.ttf ttf/ToyonMono-Bold.ttf woff2/toyon-mono-regular.woff2 woff2/toyon-mono-bold.woff2 LICENSE.md"
# one time, one mode and no owner on every entry: nothing of this machine or this hour in the zip
(cd "$STAGE" && chmod 644 $ENTRIES && TZ=UTC touch -t "$STAMP" $ENTRIES)
rm -f dist/toyon-mono.zip
(cd "$STAGE" && TZ=UTC zip -q -9 -X "$ROOT/dist/toyon-mono.zip" $ENTRIES)

# the newest entry of the changelog, without its heading and the blank lines around it
awk '/^## /{n++; next} n==1' CHANGELOG.md | sed -e '/./,$!d' > "dist/notes-$VERSION.md"

echo "==> Toyon Mono $VERSION (Version $NAMED)"
unzip -l dist/toyon-mono.zip
echo "    dist/notes-$VERSION.md"
echo "    sha256 $(shasum -a 256 dist/toyon-mono.zip | cut -d' ' -f1)  dist/toyon-mono.zip"
