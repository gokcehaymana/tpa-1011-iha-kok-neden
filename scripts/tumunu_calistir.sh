#!/usr/bin/env bash
# Ön çalışmanın tüm adımlarını sırayla çalıştırır.
# Gerekli veri: ALFA (scripts/alfa_indir.sh) ve RflyMAD örnek verisi (scripts/rflymad_ornek_indir.sh).
set -euo pipefail
cd "$(dirname "$0")/../src"
python alfa_hazirla.py            # 1) ALFA: 46 uçuşu 5 Hz ortak eksene hizala
python deney_tespit.py            # 2) ALFA: A, B, A+B tespit deneyi (uçuş bazında ayrık 3 kat)
python alarm_kurali.py            # 3) ALFA: sabit maske yerine R2/R3 alarm kuralları
python sekiller.py                # 4) rapordaki şekiller
python rflymad_ornek_dogrula.py   # 5) RflyMAD: okuma modülünün 36 örnek vakada doğrulanması
python rflymad_tespit_ornek.py    # 6) RflyMAD: ilk tespit denemesi ve uçuş modu kuralı
cd .. && python -m pytest -q tests  # 7) testler
