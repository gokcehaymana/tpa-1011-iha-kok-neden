"""Anomali tespiti için iki temel yöntem ve değerlendirme araçları (ALFA ön çalışması).

A) Komut–takip artığı: otopilotun istediği değer (komut) ile ölçülen değer arasındaki fark.
B) Tahmin artığı: son 2 saniyeden (10 adım) bir sonraki adımı tahmin eden Ridge regresyonu;
   gerçek değerden sapma büyüdükçe skor artar.
Her iki yöntem de YALNIZCA eğitim uçuşlarının arıza öncesi (normal) bölümleriyle eğitilir.
Değerlendirme uçuş bazında ayrıktır: bir uçuşun tamamı ya eğitimde ya testte bulunur.
"""
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge
from ayarlar import ISLENMIS, HZ

GECMIS = 10        # B yönteminde girdi olarak kullanılan geçmiş adım sayısı (10 adım = 2 s)
YUZDELIK = 99.5    # eşik: eğitim-normal skorlarının %99,5'lik değeri
KAT = 3            # uçuş bazında ayrık çapraz doğrulama kat sayısı
ARDISIK = 3        # alarm için eşiğin üst üste aşılması gereken adım sayısı (0,6 s)

KOMUT = [("roll", "roll_k"), ("pitch", "pitch_k"), ("yaw", "yaw_k"), ("hava", "hava_k"),
         ("vx", "vx_k"), ("vy", "vy_k"), ("vz", "vz_k")]               # (ölçülen, komut) çiftleri
SERBEST = ["wx", "wy", "wz", "ax", "ay", "az", "gaz", "tirmanma"]       # komutu olmayan kanallar
OLCULEN = ["roll", "pitch", "hava", "vx", "vy", "vz", "wx", "wy", "wz",
           "ax", "ay", "az", "gaz", "tirmanma", "basinc"]                # B yönteminin tahmin ettiği kanallar
TUR_SIRASI = ["motor", "arizasiz", "aileron", "rudder", "elevator", "rudder+aileron"]


def yukle(yol=ISLENMIS / "ucuslar.parquet"):
    """Hizalanmış tabloyu okur ve {uçuş adı: DataFrame} sözlüğü döner."""
    v = pd.read_parquet(yol)
    return {u: g.reset_index(drop=True) for u, g in v.groupby("ucus", sort=True)}


def katlara_ayir(ucuslar):
    """Uçuşları türlerine göre sırayla 3 kata dağıtır (tabakalı, uçuş bazında ayrık)."""
    tur = pd.Series({u: d.tur.iloc[0] for u, d in ucuslar.items()})
    kat, i = {}, 0
    for t in TUR_SIRASI:
        for u in sorted(tur[tur == t].index):
            kat[u] = i % KAT
            i += 1
    return kat


def normal(d):
    """Uçuşun arıza başlamadan önceki (normal) bölümü."""
    return d[d.ariza == 0]


def yumusat(x):
    """1 saniyelik (5 adım) hareketli ortalama; yalnızca geçmiş değerleri kullanır."""
    return pd.DataFrame(x).rolling(HZ, min_periods=1).mean().values


class KomutTakip:
    """A yöntemi: kanal başına |ölçülen - komut| (komutu olmayanlarda |değer - normal ortalama|)."""

    def artik(self, d):
        r = []
        for m, k in KOMUT:
            e = d[m].values - d[k].values
            if m == "yaw":
                e = (e + 180) % 360 - 180        # açı farkını -180..180 aralığına sar
            r.append(np.abs(e))
        for c in SERBEST:
            r.append(np.abs(d[c].values - self.ort[c]))
        return yumusat(np.column_stack(r))

    def fit(self, egitim):
        n = pd.concat(egitim)
        self.ort = n[SERBEST].mean()
        # her kanalı kendi %99,5'lik değerine bölerek ölçekleri eşitle
        self.olcek = np.nanpercentile(np.vstack([self.artik(e) for e in egitim]), YUZDELIK, axis=0)
        return self

    def kanal(self, d):
        return self.artik(d) / self.olcek       # kanal bazında normalize artık (1 = eşik düzeyi)

    def skor(self, d):
        return np.nanmax(self.kanal(d), axis=1) # en çok sapan kanalın değeri


class RidgeTahmin:
    """B yöntemi: son 10 adımdan bir sonraki adımı tahmin eden doğrusal model (Ridge)."""

    def __init__(self, kanallar=OLCULEN):
        self.kanallar = kanallar                                         # tahmin edilecek kanallar (ALFA için OLCULEN)

    def _xy(self, d):
        z = (d[self.kanallar].values - self.mu) / self.sd               # standartlaştırma
        X = np.column_stack([z[GECMIS - j - 1: len(z) - j - 1] for j in range(GECMIS)])
        return X, z[GECMIS:]

    def fit(self, egitim):
        n = pd.concat(egitim)
        self.mu = n[self.kanallar].mean().values
        self.sd = n[self.kanallar].std().values + 1e-9
        X, Y = zip(*[self._xy(e) for e in egitim])
        X, Y = np.vstack(X), np.vstack(Y)
        ok = ~np.isnan(X).any(1) & ~np.isnan(Y).any(1)                  # eksik değerli satırları at
        self.m = Ridge(alpha=1.0).fit(X[ok], Y[ok])
        self.olcek = np.nanpercentile(np.vstack([self._ham(e) for e in egitim]), YUZDELIK, axis=0)
        return self

    def _ham(self, d):
        X, Y = self._xy(d)
        P = np.full_like(Y, np.nan)
        ok = ~np.isnan(X).any(1)
        P[ok] = self.m.predict(X[ok])
        e = np.vstack([np.full((GECMIS, Y.shape[1]), np.nan), np.abs(P - Y)])  # ilk 10 adımda tahmin yok
        return yumusat(e)

    def kanal(self, d):
        return self._ham(d) / self.olcek

    def skor(self, d):
        return np.nanmax(self.kanal(d), axis=1)


def alarm_uret(skor, esik):
    """Skor eşiği ARDISIK adım üst üste aşarsa o adımda alarm (True) üretir."""
    a = np.nan_to_num(skor) > esik
    say = np.convolve(a.astype(int), np.ones(ARDISIK, int), "full")[:len(a)]
    return say >= ARDISIK


def esik_bul(model, egitim):
    """Eşik: eğitim-normal verisindeki skorların %99,5'lik değeri."""
    return np.nanpercentile(np.concatenate([model.skor(e) for e in egitim]), YUZDELIK)


def alarmlar(ucuslar, kat):
    """Her kat için modelleri eğitim katlarında eğitir, test uçuşlarında alarm dizilerini üretir."""
    out = {}
    for k in range(KAT):
        test = [u for u in ucuslar if kat[u] == k]
        egitim = [normal(ucuslar[u]) for u in ucuslar if kat[u] != k]
        for Model, ad in [(KomutTakip, "A"), (RidgeTahmin, "B")]:
            m = Model().fit(egitim)
            esik = esik_bul(m, egitim)
            for u in test:
                d = out.setdefault(u, {"kat": k})
                skor = m.skor(ucuslar[u])
                d[ad] = alarm_uret(skor, esik)
                d[ad + "_skor"], d[ad + "_esik"] = skor, esik
                d[ad + "_kanal"] = m.kanal(ucuslar[u])
    return out


def degerlendir(ucuslar, al, kural, maske_s=None, maske_dizi=None):
    """Uçuş düzeyinde tespit oranı, medyan gecikme ve saat başına yanlış alarm olayı hesaplar.

    kural: "A", "B" veya "A+B" (ikisinden biri alarm verirse alarm).
    maske_s: kaydın başındaki bu kadar saniyede alarmlar yok sayılır.
    maske_dizi: uçuşa özgü maske uzunluğu (adım cinsinden) sözlüğü.
    """
    rows = []
    for u, a in al.items():
        d = ucuslar[u]
        et = d.ariza.values
        alarm = {"A": a["A"], "B": a["B"], "A+B": a["A"] | a["B"]}[kural].copy()
        m = maske_dizi[u] if maske_dizi is not None else int((maske_s or 0) * HZ)
        alarm[:m] = False
        an = alarm & (et == 0)                                           # arıza öncesi alarmlar = yanlış alarm
        r = {"ucus": u, "tur": d.tur.iloc[0], "normal_s": (et == 0).sum() / HZ,
             "ya": int(np.sum(np.diff(np.concatenate([[0], an.astype(int)])) == 1)),  # yanlış alarm OLAY sayısı
             "maske_s": m / HZ}
        if et.any():
            b = int(np.argmax(et))                                       # arıza başlangıç adımı
            ilk = np.where(alarm[b:])[0]
            r.update(tespit=bool(len(ilk)), gecikme=ilk[0] / HZ if len(ilk) else np.nan, baslangic_s=b / HZ)
        rows.append(r)
    df = pd.DataFrame(rows)
    ar = df[df.tur != "arizasiz"]
    oz = {"tespit": f"{int(ar.tespit.sum())}/{len(ar)}", "oran": round(ar.tespit.mean() * 100, 1),
          "medyan_gecikme": round(ar.gecikme.median(), 1),
          "ya_olay": int(df.ya.sum()), "ya_saat": round(df.ya.sum() / (df.normal_s.sum() / 3600), 1)}
    return df, oz
