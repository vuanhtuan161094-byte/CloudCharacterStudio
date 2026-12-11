#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd)"
VENDOR="$ROOT/.de_vendor"
mkdir -p "$VENDOR/mpfb" "$VENDOR/assets" "$ROOT/output/de01"
bash scripts/install_blender.sh
BLENDER="$ROOT/.blender/blender"
COMMIT=d0a32e57a7f915cb2f2b95410e2117648c7bbb7e
curl --fail --location --retry 2 --max-time 240 "https://codeload.github.com/makehumancommunity/mpfb2/tar.gz/$COMMIT" -o "$VENDOR/mpfb.tar.gz"
tar -xzf "$VENDOR/mpfb.tar.gz" --strip-components=1 -C "$VENDOR/mpfb"
grep -q 'version = "2.0.18"' "$VENDOR/mpfb/src/mpfb/blender_manifest.toml"
"$BLENDER" --command extension build --source-dir "$VENDOR/mpfb/src/mpfb" --output-dir "$VENDOR"
ZIP="$(find "$VENDOR" -maxdepth 1 -name 'mpfb*.zip' -print -quit)"
test -n "$ZIP"
"$BLENDER" --command extension install-file -r user_default -e "$ZIP"
PACK="$VENDOR/system_assets.zip"
curl --fail --location --retry 1 --max-time 240 "https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" -o "$PACK" || curl --fail --location --retry 1 --max-time 240 "https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" -o "$PACK"
sha256sum "$VENDOR/mpfb.tar.gz" "$ZIP" "$PACK" > "$ROOT/output/de01/download_sha256.txt"
unzip -q "$PACK" -d "$VENDOR/assets"
"$BLENDER" -b --python-exit-code 1 --python "$ROOT/dark_empress/build.py" -- "$ROOT/dark_empress/preset.json" "$VENDOR/assets" "$ROOT/output/de01" 2>&1 | tee "$ROOT/output/de01/blender.log"
