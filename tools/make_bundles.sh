#!/usr/bin/env bash
# Pack the release files into one ZIP per operating system.
#
#   bash tools/make_bundles.sh DIR
#
# DIR holds the built programs; the ZIPs are written next to them. The single
# files stay in the release: the self-update of installations downloads them.
set -euo pipefail

cd "${1:?usage: make_bundles.sh DIR}"

zip -9 -j -q TireStorageManager-windows-x64.zip TSM-Installer.exe TireStorageManager.exe

for arch in x86_64 aarch64; do
    chmod 755 "TireStorageManager-linux-$arch" install-linux.sh
    zip -9 -j -q "TireStorageManager-linux-$arch.zip" \
        install-linux.sh "TireStorageManager-linux-$arch"
done
