"""ALFA veri setini (Keipour vd., 2021) 5 Hz'lik ortak zaman eksenine hizalar.

Her uçuş klasöründeki ilgili ROS konuları (CSV) okunur; her konu en yakın GEÇMİŞ
değeriyle (merge_asof, direction="backward") ızgaraya yerleştirilir. Böylece hiçbir
zaman adımında gelecekteki bir ölçüm kullanılmaz (nedensel hizalama).
Çıktı: data/processed/ucuslar.parquet
"""
import glob, os
import numpy as np, pandas as pd
from ayarlar import ALFA_HAM, ISLENMIS, HZ


def oku(klasor, konu, kolonlar, adlar):
    """Bir uçuş klasöründen tek bir mavros konusunu okur ve sütunları Türkçe kısa adlara çevirir."""
    f = glob.glob(f"{klasor}/*-mavros-{konu}.csv")
    if not f:
        return None
    x = pd.read_csv(f[0], usecols=["%time"] + kolonlar)   # %time: nanosaniye cinsinden zaman damgası
    x.columns = ["t"] + adlar
    return x.sort_values("t")


def tur_bul(ad):
    """Klasör adından arıza türünü çıkarır; etiketi olmayan uçuş için None döner."""
    a = ad.lower()
    if "no_failure" in a: return "arizasiz"
    if "engine" in a: return "motor"
    if "elevator" in a: return "elevator"
    if "rudder" in a and "aileron" in a: return "rudder+aileron"
    if "rudder" in a: return "rudder"
    if "aileron" in a: return "aileron"
    return None                                            # ör. no_ground_truth uçuşu


# (konu, okunacak sütunlar, yeni adlar). "_k" eki komut (istenen) değeri gösterir.
KONULAR = [
    ("nav_info-roll", ["field.commanded", "field.measured"], ["roll_k", "roll"]),
    ("nav_info-pitch", ["field.commanded", "field.measured"], ["pitch_k", "pitch"]),
    ("nav_info-yaw", ["field.commanded", "field.measured"], ["yaw_k", "yaw"]),
    ("nav_info-airspeed", ["field.commanded", "field.measured"], ["hava_k", "hava"]),
    ("nav_info-velocity", ["field.des_x", "field.des_y", "field.des_z", "field.meas_x", "field.meas_y", "field.meas_z"],
     ["vx_k", "vy_k", "vz_k", "vx", "vy", "vz"]),
    ("imu-data", ["field.angular_velocity.x", "field.angular_velocity.y", "field.angular_velocity.z",
                  "field.linear_acceleration.x", "field.linear_acceleration.y", "field.linear_acceleration.z"],
     ["wx", "wy", "wz", "ax", "ay", "az"]),
    ("vfr_hud", ["field.throttle", "field.climb"], ["gaz", "tirmanma"]),
    ("imu-atm_pressure", ["field.fluid_pressure"], ["basinc"]),
    ("wind_estimation", ["field.twist.linear.x", "field.twist.linear.y"], ["ruzgar_x", "ruzgar_y"]),
]


def ucus_hazirla(klasor):
    """Tek uçuşu 5 Hz ızgaraya hizalar ve arıza etiketini ekler."""
    ad = os.path.basename(klasor)
    tur = tur_bul(ad)
    if tur is None:
        return None
    konular = [oku(klasor, *k) for k in KONULAR]
    t0 = max(k.t.iloc[0] for k in konular)               # tüm konuların veri verdiği ilk an
    t1 = min(k.t.iloc[-1] for k in konular)              # tüm konuların veri verdiği son an
    izgara = pd.DataFrame({"t": np.arange(t0, t1, int(1e9 / HZ), dtype=np.int64)})
    for k in konular:
        izgara = pd.merge_asof(izgara, k, on="t", direction="backward")
    f = glob.glob(f"{klasor}/*failure_status-*.csv")     # arızanın enjekte edildiği an
    baslangic = pd.read_csv(f[0])["%time"].iloc[0] if f else None
    izgara["ariza"] = 0 if baslangic is None else (izgara.t >= baslangic).astype(int)
    izgara["ucus"], izgara["tur"] = ad, tur
    izgara["zaman_s"] = (izgara.t - t0) / 1e9
    return izgara


def main():
    parcalar = [ucus_hazirla(d) for d in sorted(glob.glob(f"{ALFA_HAM}/carbonZ*"))]
    v = pd.concat([p for p in parcalar if p is not None], ignore_index=True)
    v.to_parquet(ISLENMIS / "ucuslar.parquet")
    u = v.groupby("ucus").agg(tur=("tur", "first"), sure=("zaman_s", "max"), ariza=("ariza", "sum"))
    print(len(u), "uçuş;", u.tur.value_counts().to_dict())
    print("toplam dk:", round(u.sure.sum() / 60, 1), "| arıza sonrası dk:", round(u.ariza.sum() / HZ / 60, 1))


if __name__ == "__main__":
    main()
