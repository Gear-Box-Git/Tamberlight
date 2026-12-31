#!/bin/sh
# Downloads the CC0 source data the character scripts read. Usage: fetch_sources.sh <dir>
# Only the mpfb2 (CC0) and ara3d-data (CC0) files are used. No motion capture is used.
set -eu
out=$1; mkdir -p "$out/anny" "$out/ara"
pip download anny==0.6.2 --no-deps --only-binary :all: -d "$out" -q
python3 -I -m zipfile -e "$out"/anny-0.6.2-*.whl "$out/anny"
curl -sSf -o "$out/ara.tgz" https://registry.npmjs.org/ara3d-data/-/ara3d-data-1.4.0.tgz
tar xzf "$out/ara.tgz" -C "$out/ara" --no-same-owner
