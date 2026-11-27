"""Ön çalışma raporundaki şekilleri üretir (results/sekiller/*.png)."""
import pickle, warnings
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ayarlar import ISLENMIS, SONUC, SEKIL, HZ
from tespit import yukle

warnings.filterwarnings("ignore")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False})
MAVI, TURUNCU, GRI, KIRMIZI = "#1f4e79", "#d9822b", "#8c8c8c", "#b03a2e"


def ornek_ucus(U, al, ucus, eksen, baslik):
    """Bir uçuşun B skoru, eşiği, arıza anı, ilk 20 s ve alarmları."""
    d, a = U[ucus], al[ucus]
    t = d.zaman_s.values
    eksen.plot(t, a["B_skor"], color=MAVI, lw=0.8, label="B skoru (tahmin artığı)")
    eksen.axhline(a["B_esik"], color=GRI, ls="--", lw=0.8, label="eşik (eğitim-normal %99,5)")
    eksen.axvspan(0, 20, color=GRI, alpha=0.12, label="ilk 20 s")
    if d.ariza.any():
        eksen.axvline(t[np.argmax(d.ariza.values)], color=KIRMIZI, lw=1.2, label="arıza başlangıcı")
    al_t = t[a["B"]]
    eksen.scatter(al_t, np.full(len(al_t), a["B_esik"] * 0.15), marker="|", color=TURUNCU, s=40, label="alarm")
    eksen.set_yscale("log"); eksen.set_xlabel("zaman (s)"); eksen.set_ylabel("skor (log)")
    eksen.set_title(baslik, fontsize=9, loc="left")


def main():
    U = yukle()
    al = pickle.load(open(ISLENMIS / "alarmlar.pkl", "rb"))
    # Şekil 2: bir motor arızalı ve bir arızasız uçuş
    motor = sorted(u for u in U if U[u].tur.iloc[0] == "motor")[0]
    temiz = sorted(u for u in U if U[u].tur.iloc[0] == "arizasiz")
    temiz = max(temiz, key=lambda u: al[u]["B"][:20 * HZ].sum())         # ilk 20 s'de alarm üreten arızasız uçuş
    fig, ax = plt.subplots(2, 1, figsize=(7.2, 4.6), constrained_layout=True)
    ornek_ucus(U, al, motor, ax[0], f"(a) Motor arızalı uçuş: {motor.replace('carbonZ_', '')}")
    ornek_ucus(U, al, temiz, ax[1], f"(b) Arızasız uçuş: {temiz.replace('carbonZ_', '')}")
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, fontsize=7, ncol=5, loc="outside upper center", frameon=False)
    fig.savefig(SEKIL / "sekil2_ornek_ucus.png", dpi=200); plt.close(fig)

    # Şekil 3: arıza türüne göre tespit
    t = pd.read_csv(SONUC / "tur_bazinda_tespit.csv")
    turler = ["motor", "aileron", "rudder", "elevator", "rudder+aileron"]
    fig, ax = plt.subplots(figsize=(7.2, 2.8), constrained_layout=True)
    w = 0.26
    for i, (y, c) in enumerate([("A", GRI), ("B", MAVI), ("A+B", TURUNCU)]):
        s = t[t.yontem == y].set_index("tur").loc[turler]
        bars = ax.bar(np.arange(len(turler)) + (i - 1) * w, s.tespit / s.toplam * 100, w, color=c, label=y)
        for b, (k, n) in zip(bars, zip(s.tespit, s.toplam)):
            ax.text(b.get_x() + w / 2, b.get_height() + 2, f"{k}/{n}", ha="center", fontsize=6.5)
    ax.set_xticks(range(len(turler)), turler); ax.set_ylabel("tespit edilen uçuş (%)"); ax.set_ylim(0, 115)
    fig.legend(frameon=False, ncol=3, fontsize=8, loc="outside upper center")
    fig.savefig(SEKIL / "sekil3_tur_bazinda.png", dpi=200); plt.close(fig)

    # Şekil 4: alarm kuralları (A+B)
    k = pd.read_csv(SONUC / "alarm_kurali_tablo.csv")
    k = k[k.kural == "A+B"]
    etiket = [y.replace("R2 iç seçim 30/30/30 s", "R2 iç seçim").replace("R3 oturma ", "R3 ") for y in k.yontem]
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.6), constrained_layout=True)
    renk = [TURUNCU if "R2" in e else MAVI for e in etiket]
    ax[0].barh(etiket, k.oran, color=renk); ax[0].set_xlabel("tespit (%)"); ax[0].invert_yaxis(); ax[0].set_xlim(0, 100)
    ax[1].barh(etiket, k.ya_saat, color=renk); ax[1].set_xlabel("yanlış alarm / saat"); ax[1].invert_yaxis()
    ax[1].set_yticklabels([])
    for a_, col in [(ax[0], "oran"), (ax[1], "ya_saat")]:
        for i, v in enumerate(k[col]):
            a_.text(v + 0.8, i, f"{v:.1f}".replace(".", ","), va="center", fontsize=7)
    fig.savefig(SEKIL / "sekil4_alarm_kurali.png", dpi=200); plt.close(fig)
    print("şekiller:", sorted(p.name for p in SEKIL.glob("*.png")))


if __name__ == "__main__":
    main()
