"""RflyMAD okuma modülünün testleri.

1) Birim testleri (veri gerektirmez): arıza türü adları, TestInfo sayı ayrıştırma, senaryo anahtarı,
   sızıntısız kat ataması.
2) Örnek veri testi: data/raw/rflymad/SampleData varsa 36 vakanın tamamı okunur ve kontrol edilir;
   yoksa test atlanır (pytest "skipped" gösterir).
Çalıştırma: pytest -q tests   veya   python tests/test_rflymad.py
"""
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import rflymad_oku as R
from ayarlar import RFLY_ORNEK

INFO_SIL = {"Control Sequence": "['2,1,0.5,1,10' '1,1,5' '2,6,123450,1,0.85,1,1,1' '1,1,10']",
            "Fault Parameter": "[1.  0.85 1.  1.  1. ]"}
INFO_REAL = {"Control Sequence": "['2,1,0.50,1,10' '1,1,3' '2,6,123450,1,0.850,1,1,1' '1,1,10']",
             "Fault parameter": "[1. 0.85 1. 1. 1.]"}


def test_tur_ve_kaynak():
    assert R.tur_normal("GPS") == "gps" and R.KAYNAK["gps"] == "D"
    assert R.tur_normal("wind_affect") == "wind_affect" and R.KAYNAK["wind_affect"] == "Ç"
    assert R.KAYNAK[R.tur_normal("motor")] == "S"
    assert R.tur_normal("bilinmeyen") is None


def test_sayi_listesi():
    assert R.sayi_listesi("[1.  0.8 1. ]") == [1.0, 0.8, 1.0]
    assert R.sayi_listesi("[123450.]") == [123450.0]


def test_senaryo_anahtari_bicimden_bagimsiz():
    # sayı biçimi (0.5 / 0.50) ve bekleme süresi (1,1,5 / 1,1,3) farkı aynı senaryo sayılmalı
    assert R.senaryo_anahtari(INFO_SIL, "acce", "motor") == R.senaryo_anahtari(INFO_REAL, "acce", "motor")
    assert R.senaryo_anahtari(INFO_SIL, "acce", "motor") != R.senaryo_anahtari(INFO_SIL, "hover", "motor")


def test_kat_atamasi_sizintisiz():
    meta = pd.DataFrame({"alt_set": ["SIL", "HIL", "Real"] * 4,
                         "tur": ["motor"] * 6 + ["gps"] * 3 + ["load_lose"] * 3,
                         "senaryo": ["a"] * 3 + ["b"] * 3 + ["c"] * 3 + ["d"] * 3})
    k = R.senaryo_katlari(meta, n_kat=2)
    assert R.sizinti_kontrol(k) == 0
    assert set(k[k.tur == "load_lose"].kat) == {-1}               # yük kaybı eğitim dışında


def test_ornek_veri():
    if not RFLY_ORNEK.exists():
        import pytest
        pytest.skip("RflyMAD örnek verisi yok (data/raw/rflymad/SampleData)")
    meta, veri = R.yukle(str(RFLY_ORNEK))
    assert len(meta) == 36 and len(veri) == 36
    assert meta.ariza_baslangic_s.notna().all() and meta.offboard_giris_s.notna().all()
    fark = (meta.ariza_baslangic_s - meta.offboard_giris_s - meta.testinfo_enjeksiyon_s).abs()
    assert fark.max() < 2.0                                       # ULog ve TestInfo zamanları tutarlı
    gruplar = meta.groupby("senaryo").alt_set.apply(lambda x: "+".join(sorted(x)))
    assert len(gruplar) == 12 and (gruplar == "HIL+Real+SIL").all()
    d = next(iter(veri.values()))
    assert abs(1 / d.t.diff().median() - 5) < 1e-6
    print("36 vaka okundu; 12 senaryonun her birinde SIL+HIL+Real kopyası var; zaman farkı en çok",
          round(fark.max(), 1), "s -> TÜM KONTROLLER GEÇTİ")


if __name__ == "__main__":
    for f in [test_tur_ve_kaynak, test_sayi_listesi, test_senaryo_anahtari_bicimden_bagimsiz,
              test_kat_atamasi_sizintisiz, test_ornek_veri]:
        f(); print("geçti:", f.__name__)
