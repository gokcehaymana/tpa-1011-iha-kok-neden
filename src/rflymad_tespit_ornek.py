"""RflyMAD örnek verisinde ilk tespit denemesi ve uçuş moduna dayalı alarm kuralı.

ALFA'da tüm uçuşlar baştan sona tek modda olduğu için denenemeyen uçuş modu kuralı burada denenir:
alarmlar, araç test komutlarının verildiği OFFBOARD moduna geçip k saniye geçene kadar bastırılır.
Yöntem: B (Ridge tahmin artığı), yalnızca eğitim senaryolarının arıza öncesi bölümüyle eğitilir.
Bölme: 12 senaryo, 3 kat; aynı senaryonun SIL, HIL ve gerçek uçuş kopyası hep aynı katta.
Not: Örnek veride arızasız uçuş yoktur; yanlış alarm yalnızca arıza öncesi bölümlerde ölçülür (~20 s/vaka).
Çıktı: results/rflymad_ornek_tespit.csv
"""
import warnings
import numpy as np, pandas as pd
from ayarlar import RFLY_ORNEK, SONUC, HZ
import rflymad_oku as R
from tespit import RidgeTahmin, alarm_uret, esik_bul, normal

warnings.filterwarnings("ignore")
KANALLAR = ["roll", "pitch", "wx", "wy", "wz", "ax", "ay", "az", "vx", "vy", "vz",
            "baro_irtifa", "mx", "my", "mz", "motor0", "motor1", "motor2", "motor3"]
KURALLAR = {"maskesiz": None, "sabit 20 s": ("sabit", 20), "mod: OFFBOARD + 0 s": ("mod", 0),
            "mod: OFFBOARD + 5 s": ("mod", 5)}


def maske_adim(d, kural):
    if kural is None:
        return 0
    tip, k = kural
    if tip == "sabit":
        return int(k * HZ)
    t_off = R.offboard_giris_s(d)
    return len(d) if t_off is None else int(np.searchsorted(d.t.values, t_off + k))


def main():
    meta, veri = R.yukle(str(RFLY_ORNEK))
    meta = R.senaryo_katlari(meta, n_kat=3, tohum=0)
    satir = []
    for k in sorted(meta.kat.unique()):
        egit = [normal(veri[f]) for f in meta[meta.kat != k].klasor]
        m = RidgeTahmin(KANALLAR).fit(egit)
        esik = esik_bul(m, egit)
        for _, r in meta[meta.kat == k].iterrows():
            d = veri[r.klasor]
            alarm0 = alarm_uret(m.skor(d), esik)
            for ad, kural in KURALLAR.items():
                a = alarm0.copy(); a[:maske_adim(d, kural)] = False
                et = d.ariza.values; b = int(np.argmax(et))
                an = a & (et == 0)
                ilk = np.where(a[b:])[0]
                satir.append({"kural": ad, "alt_set": r.alt_set, "tur": r.tur, "vaka": r.vaka,
                              "tespit": bool(len(ilk)), "gecikme_s": ilk[0] / HZ if len(ilk) else np.nan,
                              "ya": int(np.sum(np.diff(np.concatenate([[0], an.astype(int)])) == 1)),
                              "normal_s": (et == 0).sum() / HZ})
    df = pd.DataFrame(satir)
    oz = df.groupby(["kural", "alt_set"], sort=False).apply(lambda g: pd.Series({
        "tespit": f"{int(g.tespit.sum())}/{len(g)}", "medyan_gecikme_s": round(g.gecikme_s.median(), 1),
        "ya_olay": int(g.ya.sum()), "normal_dk": round(g.normal_s.sum() / 60, 1),
        "ya_saat": round(g.ya.sum() / (g.normal_s.sum() / 3600), 1)}))
    print(oz.to_string())
    df.to_csv(SONUC / "rflymad_ornek_tespit.csv", index=False)


if __name__ == "__main__":
    main()
