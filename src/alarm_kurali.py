"""Sabit 20 s ısınma maskesinin yerine denenen alarm kuralları (danışman toplantısı, 16.11.2026).

Uçuş moduna dayalı kural ALFA'da uygulanamadı: 47 uçuşun tamamı kayıt başından sonuna GUIDED
modunda (mavros-state), mod geçişi yok. Bu yüzden iki alternatif denendi:
  R2 - İç seçim: maske süresi {0, 10, 20, 30} s arasından YALNIZCA eğitim katlarında iç çapraz
       doğrulama ile seçilir; test katı seçimde hiç görülmez.
  R3 - Oturma kuralı: komut-takip artıkları (yuvarlanma, yunuslama, hava hızı) ilk kez k saniye
       boyunca eşik altında kalana kadar alarmlar bastırılır.
Çıktı: results/alarm_kurali_tablo.csv
"""
import glob, pickle, warnings
import numpy as np, pandas as pd
from ayarlar import ALFA_HAM, ISLENMIS, SONUC, HZ
from tespit import (yukle, katlara_ayir, normal, alarm_uret, esik_bul, degerlendir,
                    KomutTakip, RidgeTahmin, KAT)

warnings.filterwarnings("ignore")
ADAY = [0, 10, 20, 30]      # aday maske süreleri (s)
TAKIP = [0, 1, 3]           # A yönteminin kanal sırasında roll, pitch, hava hızı


def mod_kontrol():
    """Her uçuşta görülen uçuş modlarını listeler (mod geçişi var mı?)."""
    modlar = {}
    for f in glob.glob(f"{ALFA_HAM}/carbonZ*/*-mavros-state.csv"):
        modlar[f.split("/")[-2]] = sorted(pd.read_csv(f, usecols=["field.mode"])["field.mode"].unique())
    return pd.Series({k: "+".join(v) for k, v in modlar.items()}).value_counts()


def ic_alarmlar(U, K, egit_u):
    """Eğitim katları içinde iç çapraz doğrulama: her iç katı diğer eğitim katlarıyla eğitilen modelle sınar."""
    out = {}
    for k in sorted({K[u] for u in egit_u}):
        te = [u for u in egit_u if K[u] == k]
        tr = [normal(U[u]) for u in egit_u if K[u] != k]
        for Model, ad in [(KomutTakip, "A"), (RidgeTahmin, "B")]:
            m = Model().fit(tr)
            esik = esik_bul(m, tr)
            for u in te:
                out.setdefault(u, {})[ad] = alarm_uret(m.skor(U[u]), esik)
    return out


def oturma(kanal, k_s):
    """Takip artıklarının ilk kez k_s saniye boyunca eşik (=1) altında kaldığı adım."""
    alt = np.nan_to_num(np.nanmax(kanal[:, TAKIP], axis=1), nan=9) < 1.0
    n = int(k_s * HZ)
    say = np.convolve(alt.astype(int), np.ones(n, int), "full")[:len(alt)]
    i = np.where(say >= n)[0]
    return int(i[0]) if len(i) else len(alt)


def main():
    print("Uçuş modu kontrolü:\n", mod_kontrol().to_string())
    U = yukle(); K = katlara_ayir(U)
    al = pickle.load(open(ISLENMIS / "alarmlar.pkl", "rb"))
    satir = []
    for kural in ["A", "B", "A+B"]:
        for T in [0, 20]:
            satir.append({"kural": kural, "yontem": f"sabit {T} s", **degerlendir(U, al, kural, T)[1]})
        secim, maske = {}, {}
        for k in range(KAT):                              # R2: her test katı için seçim yalnızca eğitimde
            ic = ic_alarmlar(U, K, [u for u in U if K[u] != k])
            puan = [(-degerlendir(U, ic, kural, T)[1]["oran"], degerlendir(U, ic, kural, T)[1]["ya_saat"], T)
                    for T in ADAY]                        # önce tespit oranı, sonra az yanlış alarm, sonra kısa maske
            secim[k] = min(puan)[2]
            maske.update({u: secim[k] * HZ for u in U if K[u] == k})
        satir.append({"kural": kural, "yontem": "R2 iç seçim " + "/".join(f"{secim[k]}" for k in range(KAT)) + " s",
                      **degerlendir(U, al, kural, maske_dizi=maske)[1]})
        for ks in [2, 3, 5]:                              # R3: oturma kuralı
            md = {u: oturma(al[u]["A_kanal"], ks) for u in U}
            df, o = degerlendir(U, al, kural, maske_dizi=md)
            satir.append({"kural": kural, "yontem": f"R3 oturma k={ks} s", **o,
                          "medyan_maske_s": round(df.maske_s.median(), 1), "maks_maske_s": round(df.maske_s.max(), 1)})
    t = pd.DataFrame(satir)
    print(t.to_string(index=False))
    t.to_csv(SONUC / "alarm_kurali_tablo.csv", index=False)


if __name__ == "__main__":
    main()
