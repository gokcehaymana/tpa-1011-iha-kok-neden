"""RflyMAD okuma modülü (Le vd., 2025), örnek veriyle doğrulanmış yapıya göre.

Klasör yapısı (SampleData ile doğrulandı, 30.11.2026 öncesi):
    <kök>/<SIL|HIL|Real>/<uçuş durumu>/<arıza türü>/<vaka>/
      SIL, HIL : vaka = TestCase_<no>_<10 haneli kod>, TestInfo.csv, Log/*.ulg, TrueData/, TLog/
      Real     : vaka = <no>_<deneme>,  TestInfo_<tarih>.xlsx, log_*/*.ulg, rfly_real_*/ (ROS CSV)
    Uçuş durumları: hover, waypoint, velocity, circling, acce, dece
    10 haneli kod: 1. hane alt set (1 SIL, 2 HIL, 3 Real), 2. hane uçuş durumu,
                   3-4. hane arıza türü, son 6 hane sıra numarası.
TestInfo alanları: Case ID (Real: Real Flight case ID), Control Sequence, Fault ID, Fault Parameter,
    Fault injection time, Test end time.
Arıza başlangıcı: ULog'daki rfly_ctrl_lxl mesajında "id" alanının Fault ID değerini aldığı ilk an.
    (TestInfo'daki "Fault injection time" ULog başlangıcına göre değil, testin kendi saatine göredir.)
Uçuş modu: vehicle_status.nav_state (14 = OFFBOARD; test komutları bu modda verilir).
"""
import csv, glob, os, re
import numpy as np, pandas as pd

HZ = 5
KAYNAK = {  # S: sistem/aktüatör, D: sensör/veri kalitesi, Ç: çevre; S*: yük kaybı, eğitimde görülmeyen tür
    "motor": "S", "propeller": "S", "low_voltage": "S", "load_lose": "S*",
    "accelerometer": "D", "gyroscope": "D", "magnetometer": "D", "barometer": "D", "gps": "D",
    "wind_affect": "Ç", "no_fault": "-"}
OFFBOARD = 14

# PX4 ULog konuları -> kanallar (ALFA hattındaki adlara benzer)
KONULAR = {
    "vehicle_attitude": {"q[0]": "q0", "q[1]": "q1", "q[2]": "q2", "q[3]": "q3"},
    "vehicle_attitude_setpoint": {"roll_body": "roll_k", "pitch_body": "pitch_k", "yaw_body": "yaw_k"},
    "sensor_combined": {"gyro_rad[0]": "wx", "gyro_rad[1]": "wy", "gyro_rad[2]": "wz",
                        "accelerometer_m_s2[0]": "ax", "accelerometer_m_s2[1]": "ay", "accelerometer_m_s2[2]": "az"},
    "vehicle_local_position": {"vx": "vx", "vy": "vy", "vz": "vz", "z": "z"},
    "vehicle_local_position_setpoint": {"vx": "vx_k", "vy": "vy_k", "vz": "vz_k"},
    "vehicle_air_data": {"baro_alt_meter": "baro_irtifa"},
    "vehicle_magnetometer": {"magnetometer_ga[0]": "mx", "magnetometer_ga[1]": "my", "magnetometer_ga[2]": "mz"},
    "vehicle_gps_position": {"vel_n_m_s": "gps_vn", "vel_e_m_s": "gps_ve", "vel_d_m_s": "gps_vd"},
    "battery_status": {"voltage_v": "voltaj"},
    "actuator_outputs": {f"output[{i}]": f"motor{i}" for i in range(4)},
    "vehicle_status": {"nav_state": "mod"},
}


def tur_normal(ad):
    """Klasör adını standart arıza türü adına çevirir (ör. "GPS" -> "gps", "wind_affect")."""
    a = ad.lower()
    return a if a in KAYNAK else None


def testinfo_oku(klasor):
    """TestInfo dosyasını {alan: değer} sözlüğü olarak okur (SIL/HIL: csv, Real: xlsx)."""
    f = glob.glob(os.path.join(klasor, "TestInfo*"))
    if not f:
        return {}
    if f[0].lower().endswith(".csv"):
        with open(f[0], encoding="utf-8", errors="ignore") as h:
            return {r[0].strip(): r[1].strip() for r in csv.reader(h) if len(r) >= 2}
    x = pd.read_excel(f[0], header=None)
    return {str(k).strip(): str(v).strip() for k, v in zip(x[0], x[1])}


def sayi_listesi(s):
    """"[1.  0.8 1. ]" biçimindeki metni sayı listesine çevirir."""
    return [float(v) for v in re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", s or "")]


def senaryo_anahtari(info, durum, tur):
    """Uçuş durumu + arıza türü + kontrol dizisi + arıza parametreleri.
    Aynı senaryonun SIL, HIL ve (varsa) gerçek uçuş kopyaları aynı anahtarı alır."""
    # sayılar biçimden bağımsız karşılaştırılır (gerçek uçuşta "0.80", simülasyonda "0.8" yazılabiliyor)
    # "1,1,x" komutları yalnızca x saniye beklemedir; bekleme süresi farklı olsa da senaryo aynı sayılır
    komutlar = [",".join(f"{float(v):g}" for v in k.split(","))
                for k in re.findall(r"'([^']*)'", info.get("Control Sequence", ""))]
    seq = ";".join(k for k in komutlar if not k.startswith("1,1,"))
    par = ",".join(f"{v:g}" for v in sayi_listesi(info.get("Fault Parameter", info.get("Fault parameter", ""))))
    return f"{durum}|{tur}|{seq}|{par}"


def tara(kok):
    """Tüm vaka klasörlerini bulur; her vaka için meta bilgi satırı döner."""
    satir = []
    for alt in ["SIL", "HIL", "Real"]:
        for klasor in sorted(glob.glob(os.path.join(kok, alt, "*", "*", "*"))):
            if not os.path.isdir(klasor):
                continue
            durum, tur_ad, vaka = klasor.split(os.sep)[-3:]
            tur = tur_normal(tur_ad)
            info = testinfo_oku(klasor)
            if tur is None or not info:
                continue
            satir.append({"klasor": klasor, "alt_set": alt, "durum": durum, "tur": tur, "kaynak": KAYNAK[tur],
                          "vaka": vaka, "fault_id": (sayi_listesi(info.get("Fault ID")) or [np.nan])[0],
                          "testinfo_enjeksiyon_s": float(info.get("Fault injection time", "nan")),
                          "senaryo": senaryo_anahtari(info, durum, tur)})
    return pd.DataFrame(satir)


def ulog_yolu(klasor):
    f = sorted(glob.glob(os.path.join(klasor, "**", "*.ulg"), recursive=True))
    return f[0] if f else None


def euler(q):
    """Kuaterniyonu (q0..q3) yuvarlanma, yunuslama, sapma açılarına (derece) çevirir."""
    q0, q1, q2, q3 = q.T
    return (np.degrees(np.arctan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1 ** 2 + q2 ** 2))),
            np.degrees(np.arcsin(np.clip(2 * (q0 * q2 - q3 * q1), -1, 1))),
            np.degrees(np.arctan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2 ** 2 + q3 ** 2))))


def ucus_oku(klasor, fault_id=None):
    """Tek vakayı 5 Hz ızgaraya nedensel (geleceğe bakmadan) hizalar.
    Dönen tablo: t (ULog başlangıcından saniye), kanallar, mod, ariza (0/1)."""
    from pyulog import ULog
    yol = ulog_yolu(klasor)
    if yol is None:
        return None
    u = ULog(yol, list(KONULAR) + ["rfly_ctrl_lxl"])
    veri = {d.name: pd.DataFrame(d.data) for d in u.data_list if d.multi_id == 0}
    t0, t1 = u.start_timestamp, u.last_timestamp
    izgara = pd.DataFrame({"timestamp": np.arange(t0, t1, int(1e6 / HZ), dtype=np.int64)})
    for konu, eslem in KONULAR.items():
        if konu not in veri:
            continue
        x = veri[konu]
        m = {a: b for a, b in eslem.items() if a in x}
        x = x[["timestamp", *m]].rename(columns=m).sort_values("timestamp")
        x["timestamp"] = x["timestamp"].astype(np.int64)
        izgara = pd.merge_asof(izgara, x, on="timestamp", direction="backward")
    if {"q0", "q1", "q2", "q3"} <= set(izgara):
        izgara["roll"], izgara["pitch"], izgara["yaw"] = euler(izgara[["q0", "q1", "q2", "q3"]].values)
        izgara = izgara.drop(columns=["q0", "q1", "q2", "q3"])
    for c in ["roll_k", "pitch_k", "yaw_k"]:
        if c in izgara:
            izgara[c] = np.degrees(izgara[c])
    izgara["t"] = (izgara.timestamp - t0) / 1e6
    # arıza başlangıcı: rfly_ctrl_lxl.id ilk kez Fault ID değerini aldığında
    baslangic = None
    if fault_id is not None and not np.isnan(fault_id) and "rfly_ctrl_lxl" in veri:
        r = veri["rfly_ctrl_lxl"]
        i = np.where(r["id"].values == int(fault_id))[0]
        if len(i):
            baslangic = int(r["timestamp"].values[i[0]])
    izgara["ariza"] = 0 if baslangic is None else (izgara.timestamp >= baslangic).astype(int)
    izgara.attrs["ariza_baslangic_s"] = None if baslangic is None else (baslangic - t0) / 1e6
    izgara.attrs["sure_s"] = (t1 - t0) / 1e6
    return izgara.drop(columns="timestamp")


def offboard_giris_s(d):
    """OFFBOARD moduna ilk geçiş anı (s); yoksa None."""
    i = np.where(d["mod"].values == OFFBOARD)[0] if "mod" in d else []
    return float(d.t.values[i[0]]) if len(i) else None


def yukle(kok):
    """Tüm vakaları okur; (meta tablo, {vaka klasörü: veri tablosu}) döner."""
    meta = tara(kok)
    veriler, ek = {}, []
    for _, r in meta.iterrows():
        d = ucus_oku(r.klasor, r.fault_id if r.tur != "no_fault" else None)
        if d is None:
            ek.append({}); continue
        veriler[r.klasor] = d
        ek.append({"ulog_sure_s": round(d.attrs["sure_s"], 1),
                   "ariza_baslangic_s": d.attrs["ariza_baslangic_s"],
                   "offboard_giris_s": offboard_giris_s(d)})
    return pd.concat([meta, pd.DataFrame(ek)], axis=1), veriler


def senaryo_katlari(meta, n_kat=5, tohum=0):
    """Aynı senaryonun SIL, HIL ve gerçek uçuş kopyaları her zaman aynı kata düşer (sızıntı yok).
    Yük kaybı vakaları eğitim dışında tutulur (kat = -1)."""
    rng = np.random.default_rng(tohum)
    kat = {}
    for tur, g in meta[meta.tur != "load_lose"].groupby("tur"):
        s = np.array(sorted(g.senaryo.unique()), dtype=object)
        rng.shuffle(s)
        for i, x in enumerate(s):
            kat[x] = i % n_kat
    return meta.assign(kat=meta.senaryo.map(kat).fillna(-1).astype(int))


def sizinti_kontrol(meta):
    """Aynı senaryonun farklı katlara düştüğü durum sayısı (0 olmalı)."""
    s = meta[meta.kat >= 0].groupby("senaryo").kat.nunique()
    return int((s > 1).sum())
