#!/usr/bin/env bash
# Ön çalışmanın tüm adımlarını sırayla çalıştırır (ALFA verisi indirilmiş olmalı).
set -euo pipefail
cd "$(dirname "$0")/../src"
python alfa_hazirla.py      # 1) 46 uçuşu 5 Hz ortak eksene hizala
python deney_tespit.py      # 2) A, B, A+B tespit deneyi (uçuş bazında ayrık 3 kat)
python alarm_kurali.py      # 3) sabit maske yerine R2/R3 alarm kuralları
python sekiller.py          # 4) rapordaki şekiller
cd .. && python tests/test_rflymad_sentetik.py   # 5) RflyMAD okuma modülü testi
