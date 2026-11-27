#!/usr/bin/env bash
# ALFA işlenmiş verisini (Keipour vd., 2021; figshare, ~272 MB) indirip data/raw/alfa/ altına açar.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw/alfa
curl -L -o data/raw/alfa/processed.zip https://ndownloader.figshare.com/files/24095870
unzip -q -o data/raw/alfa/processed.zip -d data/raw/alfa
echo "Tamam: data/raw/alfa/processed/ altında $(ls data/raw/alfa/processed | wc -l) uçuş klasörü var."
