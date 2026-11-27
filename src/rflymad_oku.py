"""RflyMAD okuma modülü (Le vd., 2025 makalesinde belgelenen klasör yapısına göre).
Yapı: <kök>/<alt-veri seti: SIL|HIL|Real>/<uçuş durumu>/<arıza türü>/<case_N>/{TestInfo.CSV, *.ulg veya ulog CSV'leri, ...}
Çıktı: ALFA hattıyla aynı biçimde 5 Hz tablo (ucus, alt_set, durum, tur, kaynak, senaryo, t, kanallar..., ariza).
NOT: TestInfo sütun adları ve arıza başlangıç alanı makalede verilmediği için ADAY listeleriyle aranır;
gerçek veri geldiğinde ilk iş bu listeleri doğrulamak."""
import glob, os, re, numpy as np, pandas as pd
HZ = 5
KAYNAK = {  # S: sistem/aktüatör, D: sensör/veri, Ç: çevre; Yük kaybı eğitimde görülmeyen tür
    "motor": "S", "propeller": "S", "low_voltage": "S", "load_lose": "S*",
    "accelerometer": "D", "gyroscope": "D", "magnetometer": "D", "barometer": "D", "gps": "D", "sensor_noise": "D",
    "wind": "Ç", "no_fault": "-"}
def tur_normal(ad):
    """Klasör adını (ör. "Motor", "GPS_Fault") standart arıza türü adına çevirir."""
    a = re.sub(r"[^a-z]", "", ad.lower())
    for anahtar, t in [("motor","motor"),("prop","propeller"),("voltage","low_voltage"),("load","load_lose"),
                       ("acc","accelerometer"),("gyro","gyroscope"),("mag","magnetometer"),("baro","barometer"),
                       ("gps","gps"),("noise","sensor_noise"),("wind","wind"),("nofault","no_fault"),("normal","no_fault")]:
        if anahtar in a: return t
    return None
def alt_set(ad):
    """Klasör adından alt veri setini (SIL, HIL veya Real) bulur."""
    a = ad.lower(); return "SIL" if "sil" in a else "HIL" if "hil" in a else "Real" if "real" in a else None

# PX4 ULog konuları -> kanallar (ALFA'daki kanallarla eşleşecek şekilde)
KONULAR = {
    "vehicle_attitude": {"q[0]": "q0", "q[1]": "q1", "q[2]": "q2", "q[3]": "q3"},
    "vehicle_attitude_setpoint": {"roll_body": "roll_k", "pitch_body": "pitch_k", "yaw_body": "yaw_k"},
    "sensor_combined": {"gyro_rad[0]": "wx", "gyro_rad[1]": "wy", "gyro_rad[2]": "wz",
                        "accelerometer_m_s2[0]": "ax", "accelerometer_m_s2[1]": "ay", "accelerometer_m_s2[2]": "az"},
    "vehicle_local_position": {"vx": "vx", "vy": "vy", "vz": "vz"},
    "vehicle_local_position_setpoint": {"vx": "vx_k", "vy": "vy_k", "vz": "vz_k"},
    "vehicle_air_data": {"baro_alt_meter": "baro_irtifa"},
    "battery_status": {"voltage_v": "voltaj"},
    "actuator_outputs": {f"output[{i}]": f"motor{i}" for i in range(4)},
}
ARIZA_ZAMANI_ADAY = ["fault_time", "FaultTime", "inject_time", "InjectTime", "fault_start", "FaultStartTime"]

def testinfo_oku(klasor):
    """Vakanın TestInfo.CSV dosyasındaki ilk satırı sözlük olarak döner (yoksa boş sözlük)."""
    f = [p for p in glob.glob(os.path.join(klasor, "*")) if os.path.basename(p).lower() == "testinfo.csv"]
    if not f: return {}
    ti = pd.read_csv(f[0]); return ti.iloc[0].to_dict() if len(ti) else {}

def konulari_oku(klasor):
    """Önce .ulg (pyulog), yoksa ulog2csv çıktısı <ad>_<konu>_<n>.csv dosyaları."""
    out = {}; ulg = glob.glob(os.path.join(klasor, "**", "*.ulg"), recursive=True)
    if ulg:
        from pyulog import ULog
        u = ULog(ulg[0], list(KONULAR))
        for d in u.data_list:
            if d.multi_id == 0 and d.name in KONULAR: out[d.name] = pd.DataFrame(d.data)
        return out
    for konu in KONULAR:
        f = glob.glob(os.path.join(klasor, "**", f"*_{konu}_0.csv"), recursive=True)
        if f: out[konu] = pd.read_csv(f[0])
    return out

def euler(q):
    """Kuaterniyonu (q0..q3) yuvarlanma, yunuslama ve sapma açılarına (derece) çevirir."""
    q0, q1, q2, q3 = q.T
    return (np.degrees(np.arctan2(2*(q0*q1+q2*q3), 1-2*(q1**2+q2**2))),
            np.degrees(np.arcsin(np.clip(2*(q0*q2-q3*q1), -1, 1))),
            np.degrees(np.arctan2(2*(q0*q3+q1*q2), 1-2*(q2**2+q3**2))))

def ucus_oku(klasor):
    """Tek vakayı 5 Hz ızgaraya nedensel olarak hizalar (ALFA hattıyla aynı yaklaşım)."""
    k = konulari_oku(klasor)
    if "vehicle_attitude" not in k: return None
    t0 = max(v.timestamp.min() for v in k.values()); t1 = min(v.timestamp.max() for v in k.values())
    izgara = pd.DataFrame({"timestamp": np.arange(t0, t1, 1e6 / HZ).astype(np.int64)})
    for konu, kol in k.items():
        m = {a: b for a, b in KONULAR[konu].items() if a in kol}
        if not m: continue
        x = kol[["timestamp", *m]].rename(columns=m).sort_values("timestamp")
        izgara = pd.merge_asof(izgara, x, on="timestamp", direction="backward")  # nedensel hizalama
    if {"q0","q1","q2","q3"} <= set(izgara):
        izgara["roll"], izgara["pitch"], izgara["yaw"] = euler(izgara[["q0","q1","q2","q3"]].values)
        izgara = izgara.drop(columns=["q0","q1","q2","q3"])
    for c in ["roll_k","pitch_k","yaw_k"]:
        if c in izgara: izgara[c] = np.degrees(izgara[c])
    izgara["t"] = (izgara.timestamp - izgara.timestamp.iloc[0]) / 1e6
    return izgara.drop(columns="timestamp")

def tara(kok):
    """Tüm case klasörlerini bul; meta bilgisi + SIL–HIL eşleştirme anahtarı (senaryo)."""
    satir = []
    for ti in glob.glob(os.path.join(kok, "**", "[Tt]est[Ii]nfo.[Cc][Ss][Vv]"), recursive=True):
        case = os.path.dirname(ti); p = os.path.relpath(case, kok).split(os.sep)
        if len(p) < 4: continue
        a, durum, tur, c = alt_set(p[0]), p[1], tur_normal(p[2]), p[3]
        satir.append({"klasor": case, "alt_set": a, "durum": durum, "tur": tur, "kaynak": KAYNAK.get(tur),
                      "case": c, "senaryo": f"{durum}|{tur}|{c}" if a in ("SIL", "HIL") else f"real|{case}"})
    return pd.DataFrame(satir)

def ariza_baslangic(meta, tablo):
    """Arıza başlangıç zamanını TestInfo içindeki aday alan adlarından bulur; bulunamazsa None."""
    for a in ARIZA_ZAMANI_ADAY:
        if a in meta and pd.notna(meta[a]): return float(meta[a])
    return None

def yukle(kok):
    """Kök klasördeki tüm vakaları okur; (meta tablo, birleşik veri tablosu) döner."""
    m = tara(kok); parcalar = []
    for _, r in m.iterrows():
        d = ucus_oku(r.klasor)
        if d is None: continue
        tb = ariza_baslangic(testinfo_oku(r.klasor), d)
        d["ariza"] = 0 if r.tur == "no_fault" or tb is None else (d.t >= tb).astype(int)
        for c in ["alt_set","durum","tur","kaynak","senaryo"]: d[c] = r[c]
        d["ucus"] = r.klasor; parcalar.append(d)
    return m, pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame()

def senaryo_katlari(meta, n_kat=5, tohum=0):
    """SIL ve HIL kopyaları aynı senaryo anahtarını taşır -> aynı kata düşer (sızıntı yok). Yük kaybı ayrı tutulur."""
    rng = np.random.default_rng(tohum); kat = {}
    sim = meta[meta.alt_set.isin(["SIL","HIL"]) & (meta.tur != "load_lose")]
    for tur, g in sim.groupby("tur"):
        s = np.array(sorted(g.senaryo.unique()), dtype=object); rng.shuffle(s)
        for i, x in enumerate(s): kat[x] = i % n_kat
    return meta.assign(kat=meta.senaryo.map(kat).fillna(-1).astype(int))

def sizinti_kontrol(meta):
    s = meta[meta.kat >= 0].groupby("senaryo").kat.nunique()
    return int((s > 1).sum())  # 0 olmalı
