"""Projedeki tüm klasör yolları ve ortak sabitler tek yerde tutulur.

Klasör yapısı (depo kök dizinine göre):
    data/raw/alfa/processed/   -> ALFA ham CSV dosyaları (depoya eklenmez, scripts/alfa_indir.sh ile indirilir)
    data/processed/            -> hizalanmış tablo (ucuslar.parquet), ara çıktılar
    results/                   -> sonuç tabloları ve şekiller (depoya eklenir)
"""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]          # depo kök dizini (src/'nin bir üstü)
ALFA_HAM = KOK / "data" / "raw" / "alfa" / "processed"
ISLENMIS = KOK / "data" / "processed"
SONUC = KOK / "results"
SEKIL = SONUC / "sekiller"

HZ = 5            # ALFA için ortak örnekleme frekansı (saniyede 5 örnek)
for klasor in (ISLENMIS, SONUC, SEKIL):
    klasor.mkdir(parents=True, exist_ok=True)      # klasör yoksa oluştur
