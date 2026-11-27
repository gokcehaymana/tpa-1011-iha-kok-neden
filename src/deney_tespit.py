"""Ön çalışmanın temel deneyi: A, B ve A+B yöntemlerinin uçuş bazında ayrık 3 katlı değerlendirmesi.
Çıktılar: data/processed/alarmlar.pkl, results/tespit_tablo.csv, results/tur_bazinda_tespit.csv
"""
import pickle, warnings
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from ayarlar import ISLENMIS, SONUC
from tespit import yukle, katlara_ayir, alarmlar, degerlendir

warnings.filterwarnings("ignore")                       # tümü NaN pencerelerdeki numpy uyarılarını gizle


def main():
    U = yukle()
    K = katlara_ayir(U)
    print("kat başına uçuş:", pd.Series(K).value_counts().sort_index().to_dict())
    al = alarmlar(U, K)
    pickle.dump(al, open(ISLENMIS / "alarmlar.pkl", "wb"))
    satir, tur_satir = [], []
    for kural in ["A", "B", "A+B"]:
        for T in [0, 20]:
            df, oz = degerlendir(U, al, kural, T)
            satir.append({"yontem": kural, "maske_s": T, **oz})
        df, _ = degerlendir(U, al, kural, 0)
        g = df[df.tur != "arizasiz"].groupby("tur").tespit.agg(["sum", "count"])
        for t, r in g.iterrows():
            tur_satir.append({"yontem": kural, "tur": t, "tespit": int(r["sum"]), "toplam": int(r["count"])})
    # adım düzeyinde ROC-AUC: tüm test adımlarında skorun arıza/normal ayrımı (eşikten bağımsız)
    for yontem in ["A", "B"]:
        y = np.concatenate([U[u].ariza.values for u in al])
        s = np.concatenate([np.nan_to_num(al[u][yontem + "_skor"]) for u in al])
        for r in satir:
            if r["yontem"] == yontem:
                r["roc_auc"] = round(roc_auc_score(y, s), 3)
    t = pd.DataFrame(satir)
    print(t.to_string(index=False))
    t.to_csv(SONUC / "tespit_tablo.csv", index=False)
    pd.DataFrame(tur_satir).to_csv(SONUC / "tur_bazinda_tespit.csv", index=False)


if __name__ == "__main__":
    main()
