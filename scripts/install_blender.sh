#!/usr/bin/env bash
set -euo pipefail
version=4.5.16
archive="blender-${version}-linux-x64.tar.xz"
base=https://download.blender.org/release/Blender4.5
root="${1:-$PWD/.blender}"
mkdir -p "$root"
root=$(cd "$root" && pwd)
if [ ! -x "$root/blender" ]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl --fail --location --retry 2 --max-time 300 "$base/$archive" -o "$tmp/$archive"
  curl --fail --location --retry 2 --max-time 60 "$base/blender-$version.sha256" -o "$tmp/checksums"
  (cd "$tmp"; awk -v f="$archive" '$2==f || $2=="*"f {print}' checksums > target.sha256; test -s target.sha256; sha256sum -c target.sha256)
  tar -xJf "$tmp/$archive" --strip-components=1 -C "$root"
fi
"$root/blender" --version
