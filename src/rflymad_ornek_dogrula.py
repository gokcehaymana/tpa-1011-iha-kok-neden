"""RflyMAD örnek verisinde (36 vaka: 12 SIL, 12 HIL, 12 gerçek uçuş) okuma modülünü doğrular.

Kontroller: her vaka okunuyor mu, arıza başlangıcı bulunuyor mu, OFFBOARD moduna geçiş var mı,
TestInfo'daki enjeksiyon zamanı ile ULog'dan bulunan zaman tutarlı mı, aynı senaryonun SIL/HIL/gerçek
kopyaları eşleşiyor mu ve kat ataması sızıntısız mı.
Çıktılar: results/rflymad_ornek_vakalar.csv, results/rflymad_ornek_senaryolar.csv
"""
import warnings
import pandas as pd
from ayarlar import RFLY_ORNEK, SONUC
import rflymad_oku as R

warnings.filterwarnings("ignore")


def main():
    meta, veri = R.yukle(str(RFLY_ORNEK))
    meta["offboard_sonrasi_ariza_s"] = (meta.ariza_baslangic_s - meta.offboard_giris_s).round(1)
    meta["fark_testinfo_s"] = (meta.offboard_sonrasi_ariza_s - meta.testinfo_enjeksiyon_s).round(1)
    kol = ["alt_set", "durum", "tur", "kaynak", "vaka", "ulog_sure_s", "offboard_giris_s",
           "ariza_baslangic_s", "testinfo_enjeksiyon_s", "offboard_sonrasi_ariza_s", "fark_testinfo_s"]
    pd.set_option("display.width", 220)
    print(meta[kol].sort_values(["durum", "tur", "alt_set"]).to_string(index=False))
    print("\nokunan vaka:", len(veri), "/", len(meta),
          "| arıza başlangıcı bulunan:", int(meta.ariza_baslangic_s.notna().sum()),
          "| OFFBOARD geçişi olan:", int(meta.offboard_giris_s.notna().sum()))
    s = meta.groupby("senaryo").agg(durum=("durum", "first"), tur=("tur", "first"),
                                    alt_setler=("alt_set", lambda x: "+".join(sorted(x))), n=("vaka", "count"))
    print("\nSenaryo grupları:", len(s), "| alt set bileşimleri:", s.alt_setler.value_counts().to_dict())
    k = R.senaryo_katlari(meta, n_kat=3)
    print("Aynı senaryo farklı katta:", R.sizinti_kontrol(k), "(0 olmalı)")
    meta[kol + ["senaryo"]].to_csv(SONUC / "rflymad_ornek_vakalar.csv", index=False)
    s.to_csv(SONUC / "rflymad_ornek_senaryolar.csv")


if __name__ == "__main__":
    main()
