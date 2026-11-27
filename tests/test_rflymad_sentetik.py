"""RflyMAD okuma modülünün sentetik bir klasör ağacıyla sınanması.

Gerçek RflyMAD verisi (~115 GB) henüz indirilmediği için, makaledeki yapıyı taklit eden küçük bir
ağaç üretilir: SIL ve HIL altında 5 tür x 3 vaka, Real altında 1 jiroskop vakası. Jiroskop
sinyaline arıza anından sonra +0,5 rad/s sapma eklenir.
Çalıştırma: python tests/test_rflymad_sentetik.py   (veya: pytest tests/)
"""
import sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import rflymad_oku as R

rng = np.random.default_rng(1)


def vaka_yaz(case, ariza_t):
    """100 Hz, 60 s'lik sentetik bir vaka: TestInfo.CSV + iki ulog2csv konusu."""
    case.mkdir(parents=True)
    T = np.arange(0, 60e6, 1e4).astype(np.int64)                          # mikro saniye zaman damgası
    pd.DataFrame({"fault_time": [ariza_t]}).to_csv(case / "TestInfo.CSV", index=False)
    q = np.column_stack([np.ones(len(T)), rng.normal(0, .01, (len(T), 3))])
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    pd.DataFrame({"timestamp": T, **{f"q[{i}]": q[:, i] for i in range(4)}}).to_csv(
        case / "log_vehicle_attitude_0.csv", index=False)
    g = rng.normal(0, .02, (len(T), 3))
    g[T >= ariza_t * 1e6] += .5                                            # arıza sonrası jiroskop sapması
    pd.DataFrame({"timestamp": T, **{f"gyro_rad[{i}]": g[:, i] for i in range(3)},
                  **{f"accelerometer_m_s2[{i}]": rng.normal(0, .1, len(T)) for i in range(3)}}).to_csv(
        case / "log_sensor_combined_0.csv", index=False)


def agac_uret(kok):
    for a in ["SIL", "HIL"]:
        for tur in ["Motor", "Gyroscope", "Wind", "Load_Lose", "No_Fault"]:
            for c in range(1, 4):
                vaka_yaz(kok / a / "Hover" / tur / f"case_{c}", 30.0)
    vaka_yaz(kok / "Real" / "Hover" / "Gyroscope" / "case_1", 25.0)


def test_okuma_ve_eslestirme():
    with tempfile.TemporaryDirectory() as d:
        kok = Path(d)
        agac_uret(kok)
        meta, veri = R.yukle(str(kok))
        meta = R.senaryo_katlari(meta, n_kat=3)
        print(meta.groupby(["alt_set", "tur", "kaynak"]).size().to_string())
        oran = 1 / veri.groupby("ucus").t.diff().median()
        print("vaka sayısı:", len(meta), "| satır:", len(veri), "| örnekleme (Hz):", round(oran, 2))
        assert len(meta) == 31
        assert abs(oran - 5) < 1e-6                                         # 5 Hz'e indirildi mi?
        assert R.sizinti_kontrol(meta) == 0                                 # SIL-HIL aynı senaryo farklı katta değil
        assert set(meta[meta.tur == "load_lose"].kat) == {-1}               # yük kaybı eğitim dışında
        x = veri[(veri.tur == "gyroscope") & (veri.alt_set == "Real")]
        print("arıza etiketi başlangıcı (s):", x[x.ariza == 1].t.min(),
              "| jiroskop ort. önce/sonra:", round(x[x.ariza == 0].wx.mean(), 3), round(x[x.ariza == 1].wx.mean(), 3))
        assert x[x.ariza == 1].t.min() == 25.0                              # etiket doğru anda başlıyor mu?
        print("SIL-HIL aynı senaryo farklı katta: 0 (beklenen 0) -> TÜM KONTROLLER GEÇTİ")


if __name__ == "__main__":
    test_okuma_ve_eslestirme()
