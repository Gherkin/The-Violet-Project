#!/bin/sh
# Wrap a macOS binary in a .app bundle and sign it ad hoc.
# Shared by the item editor and (later) the map editor.
#
# Usage: bundle-app.sh <binary> <app name> <bundle id> <version> <icon.png> <out dir>
# Example: bundle-app.sh target/release/itemeditor "Violet Item Editor" \
#            org.violet.itemeditor 0.1.0 icon.png dist
#
# Needs macOS: sips, iconutil and codesign.
set -eu

if [ "$#" -ne 6 ]; then
    echo "usage: $0 <binary> <app name> <bundle id> <version> <icon.png> <out dir>" >&2
    exit 2
fi

binary=$1
name=$2
bundle_id=$3
version=$4
icon=$5
out=$6

exe=$(basename "$binary")

# The values go into sed, into XML and into paths without escaping.
for value in "$exe" "$name" "$bundle_id" "$version"; do
    case $value in
    *[\&\|\\\<\>\"/]*)
        echo "error: '$value' contains one of & | \\ < > \" /" >&2
        exit 2
        ;;
    esac
done

if [ -z "$out" ]; then
    echo "error: out dir is empty" >&2
    exit 2
fi

app="$out/$name.app"
here=$(cd "$(dirname "$0")" && pwd)

rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$binary" "$app/Contents/MacOS/$exe"
chmod +x "$app/Contents/MacOS/$exe"

# Build the .icns from one PNG.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
iconset=$tmp/icon.iconset
mkdir -p "$iconset"
for size in 16 32 128 256 512; do
    double=$((size * 2))
    sips -z "$size" "$size" "$icon" --out "$iconset/icon_${size}x${size}.png" >/dev/null
    sips -z "$double" "$double" "$icon" --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$iconset" -o "$app/Contents/Resources/icon.icns"

sed \
    -e "s|@EXECUTABLE@|$exe|g" \
    -e "s|@NAME@|$name|g" \
    -e "s|@BUNDLE_ID@|$bundle_id|g" \
    -e "s|@VERSION@|$version|g" \
    "$here/Info.plist.in" >"$app/Contents/Info.plist"

# Ad hoc signature ("-"). Not notarized: Gatekeeper still warns on first open.
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"

echo "$app"
