#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd)"
VENDOR="$ROOT/.de_vendor"
mkdir -p "$VENDOR/mpfb" "$VENDOR/assets" "$ROOT/output/de01"
# Use Blender's official release download mirror, not a different version.
echo "STAGE: install Blender 4.5.16 from official mirror"
VERSION=4.5.16
NAME="blender-$VERSION-linux-x64.tar.xz"
MIRROR="https://mirror.blender.org/release/Blender4.5"
mkdir -p "$ROOT/.blender"
if [ ! -x "$ROOT/.blender/blender" ]; then
    TMP="$VENDOR/blender-download"
    mkdir -p "$TMP"
    curl --fail --location --retry 1 --connect-timeout 20 --max-time 300 "$MIRROR/$NAME" -o "$TMP/$NAME"
    curl --fail --location --retry 1 --connect-timeout 20 --max-time 60 "$MIRROR/blender-$VERSION.sha256" -o "$TMP/checksums"
    awk -v f="$NAME" '$2==f || $2=="*"f {print}' "$TMP/checksums" > "$TMP/target.sha256"
    test -s "$TMP/target.sha256"
    (cd "$TMP"; sha256sum -c target.sha256)
    cp "$TMP/target.sha256" "$ROOT/output/de01/blender_sha256.txt"
    tar -xJf "$TMP/$NAME" --strip-components=1 -C "$ROOT/.blender"
fi
"$ROOT/.blender/blender" --version
BLENDER="$ROOT/.blender/blender"
echo "STAGE: install pinned MPFB 2.0.18"
COMMIT=d0a32e57a7f915cb2f2b95410e2117648c7bbb7e
curl --fail --location --retry 2 --max-time 240 "https://codeload.github.com/makehumancommunity/mpfb2/tar.gz/$COMMIT" -o "$VENDOR/mpfb.tar.gz"
tar -xzf "$VENDOR/mpfb.tar.gz" --strip-components=1 -C "$VENDOR/mpfb"
grep -q 'version = "2.0.18"' "$VENDOR/mpfb/src/mpfb/blender_manifest.toml"
"$BLENDER" --command extension build --source-dir "$VENDOR/mpfb/src/mpfb" --output-dir "$VENDOR"
ZIP="$(find "$VENDOR" -maxdepth 1 -name 'mpfb*.zip' -print -quit)"
test -n "$ZIP"
"$BLENDER" --command extension install-file -r user_default -e "$ZIP"
echo "STAGE: fetch system assets"
PACK="$VENDOR/system_assets.zip"
curl --fail --location --retry 1 --max-time 240 "https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" -o "$PACK" || curl --fail --location --retry 1 --max-time 240 "https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" -o "$PACK"
sha256sum "$VENDOR/mpfb.tar.gz" "$ZIP" "$PACK" > "$ROOT/output/de01/download_sha256.txt"
unzip -q "$PACK" -d "$VENDOR/assets"
echo "STAGE: build, render and export"
"$BLENDER" -b --python-exit-code 1 --python "$ROOT/dark_empress/build.py" -- "$ROOT/dark_empress/preset.json" "$VENDOR/assets" "$ROOT/output/de01" 2>&1 | tee "$ROOT/output/de01/blender.log"
