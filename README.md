# TPA-1011 — İHA Uçuş Verilerindeki Anomalilerin Belirsizlik Farkındalıklı Kök Neden Analizi

**Bitirme Tezi I (CEN401) · Recep Tayyip Erdoğan Üniversitesi, Bilgisayar Mühendisliği**

| | |
|---|---|
| Takım kodu | TPA-1011 |
| Üye | Gökçe Nur Haymana (221401011) — Takım Kaptanı |
| Danışman | Dr. Öğretim Üyesi Tuğçem Partal Altunalan |

Bu depo, tezin **ön çalışma** kodlarını içerir. Proje, İHA uçuş verisinde tespit edilen bir anomalinin
kaynağını **sistem/aktüatör (S)**, **sensör/veri kalitesi (D)** veya **çevre (Ç)** olarak belirlemeyi ve bu
kararın güvenilirliğini aleatorik/epistemik belirsizlik ile raporlamayı amaçlar. Ön çalışma, yöntemin
birinci aşamasını (anomali tespiti) ve değerlendirme protokolünü (uçuş bazında ayrık bölme) ALFA veri
setinde sınar ve ana veri seti RflyMAD için okuma modülünü hazırlar.

## Klasör yapısı

```
src/
  ayarlar.py            klasör yolları ve ortak sabitler
  alfa_hazirla.py       ALFA CSV'lerini 5 Hz ortak eksene nedensel (geleceğe bakmadan) hizalar
  tespit.py             A: komut–takip artığı, B: Ridge tahmin artığı; eşik, alarm, değerlendirme
  deney_tespit.py       uçuş bazında ayrık 3 katlı tespit deneyi -> results/tespit_tablo.csv
  alarm_kurali.py       sabit 20 s maske yerine R2 (iç seçim) ve R3 (oturma) kuralları
  sekiller.py           rapordaki şekiller -> results/sekiller/
  rflymad_oku.py        RflyMAD okuma modülü (TestInfo + ULog, arıza anı, uçuş modu, S/D/Ç, senaryo eşleştirme)
  rflymad_ornek_dogrula.py   okuma modülünün RflyMAD örnek verisinde (36 vaka) doğrulanması
  rflymad_tespit_ornek.py    RflyMAD örnek verisinde ilk tespit denemesi ve uçuş modu kuralı
tests/
  test_rflymad.py       birim testleri + örnek veri testi (pytest)
scripts/
  alfa_indir.sh         ALFA verisini indirir (~272 MB)
  rflymad_ornek_indir.sh  RflyMAD örnek verisini indirir (~357 MB)
  tumunu_calistir.sh    tüm adımları sırayla çalıştırır
results/                sonuç tabloları (CSV) ve şekiller (PNG)
data/                   veri (depoya eklenmez, .gitignore)
```

## Kurulum

Python 3.11 veya üzeri gerekir. Geliştirme Python 3.13 ile yapılmıştır.

```bash
git clone <bu deponun adresi>
cd tpa-1011-iha-kok-neden
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Veri

* **ALFA** (Keipour vd., 2021): `bash scripts/alfa_indir.sh` komutu işlenmiş CSV dosyalarını figshare'den
  indirip `data/raw/alfa/processed/` altına açar. Windows'ta Git Bash ile çalıştırılabilir ya da
  <https://ndownloader.figshare.com/files/24095870> adresindeki zip elle indirilip aynı klasöre açılabilir.
* **RflyMAD** (Le vd., 2025): tamamı yaklaşık 115 GB'tır. Şimdilik veri setinin resmî örnek verisi
  (SampleData: 12 SIL, 12 HIL, 12 gerçek uçuş vakası) `bash scripts/rflymad_ornek_indir.sh` ile indirilip
  okuma modülü bu gerçek dosyalarda doğrulanmıştır.
* Veri dosyaları boyut ve lisans nedeniyle depoya eklenmez.

## Çalıştırma

```bash
bash scripts/tumunu_calistir.sh
```

veya adım adım:

```bash
cd src
python alfa_hazirla.py     # 46 uçuş; motor 23, arızasız 10, aileron 7, rudder 3, elevator 2, rudder+aileron 1
python deney_tespit.py
python alarm_kurali.py
python sekiller.py
python rflymad_ornek_dogrula.py
python rflymad_tespit_ornek.py
cd .. && python -m pytest -q tests
```

Tüm adımlar sıradan bir dizüstü bilgisayarda birkaç saniyede biter; GPU gerekmez.

## Ön bulgular (ALFA, 46 uçuş, 36 arızalı, uçuş bazında ayrık 3 kat)

| Yöntem | Tespit | Medyan gecikme | Yanlış alarm / saat | Adım düzeyi ROC-AUC |
|---|---|---|---|---|
| A — komut–takip artığı | 10/36 (%27,8) | 10,3 s | 19,3 | 0,719 |
| B — Ridge tahmin artığı | 27/36 (%75,0) | 0,6 s | 15,6 | 0,606 |
| A+B, maskesiz | 31/36 (%86,1) | 0,6 s | 29,4 | – |
| A+B, sabit 20 s maske | 31/36 (%86,1) | 0,6 s | 15,6 | – |
| **A+B, R2 (maske eğitim katlarında seçildi)** | **31/36 (%86,1)** | **0,6 s** | **12,8** | – |

* Uçuş moduna dayalı alarm kuralı ALFA'da uygulanamadı: 47 uçuşun tamamı kayıt boyunca GUIDED modunda.
* R3 (oturma) kuralında bekleme süresi uzadıkça arıza kaçırılıyor (k = 5 s'de 19/36).
* Ayrıntılar: `results/*.csv`.

## RflyMAD örnek verisi: ilk bulgular

* 36 vakanın tamamı okundu; her vakada arıza anı (ULog `rfly_ctrl_lxl` mesajı) ve OFFBOARD moduna geçiş bulundu.
  TestInfo'daki enjeksiyon zamanı, OFFBOARD'a geçişten itibaren sayılıyor (fark en çok 1,3 s).
* Örnek veride 12 senaryonun **her birinin SIL, HIL ve gerçek uçuş kopyası** var (aynı komut dizisi ve
  arıza parametreleri). Simülasyondan gerçeğe testte, test edilen gerçek uçuşun simülasyon kopyaları
  eğitimden çıkarılmalıdır; `senaryo_katlari` üç kopyayı da aynı kata koyar.
* Uçuş modu kuralı RflyMAD'de uygulanabildi, ancak örnek veride yanlış alarmları azaltmadı: yanlış alarmlar
  kalkış sırasında değil, OFFBOARD'dan ortalama 50 s sonra, manevralar sırasında oluşuyor. Örnek veride
  arızasız uçuş olmadığı ve vaka başına yaklaşık 20–100 s normal veri bulunduğu için bu sonuçlar ön
  denemedir (`results/rflymad_ornek_tespit.csv`).

## Yapay zekâ kullanımı

Ders kuralı gereği belirtilir: bu depodaki kodun yazımında ve hata ayıklamada **Claude (Anthropic)**
yapay zekâ asistanından yardım alınmıştır. Yöntem seçimleri (iki aşamalı tasarım, uçuş bazında ayrık bölme,
eşik ve alarm kuralları) danışman toplantılarında tartışılarak belirlenmiş; kod çalıştırılıp çıktıları
kontrol edilmiştir.

| Dosya | YZ katkısı |
|---|---|
| `src/ayarlar.py`, `src/alfa_hazirla.py` | YZ ile yazıldı; konu/sütun seçimleri ALFA belgelerine göre kontrol edildi |
| `src/tespit.py`, `src/deney_tespit.py` | YZ ile yazıldı; A ve B yöntemleri ön çalışma tasarımına göre |
| `src/alarm_kurali.py` | YZ ile yazıldı; R2/R3 kuralları 16.11.2026 danışman görüşmesinden sonra eklendi |
| `src/rflymad_oku.py`, `src/rflymad_ornek_dogrula.py`, `src/rflymad_tespit_ornek.py`, `tests/test_rflymad.py` | YZ ile yazıldı; RflyMAD örnek verisindeki gerçek klasör yapısına göre güncellendi |
| `src/sekiller.py`, `scripts/*.sh` | YZ ile yazıldı |
| `src/tespit.py` (Ridge kanal parametresi) | YZ ile eklendi; ALFA sonuçları değişmedi |
| `README.md` | YZ ile taslak hazırlandı, düzenlendi |

## Kaynaklar

* Keipour, A., Mousaei, M., Scherer, S. 2021. ALFA: A Dataset for UAV Fault and Anomaly Detection.
  *The International Journal of Robotics Research*, 40(2-3), 515-520. https://doi.org/10.1177/0278364920966642
* Le, X. vd. 2025. RflyMAD: A Dataset for Multicopter Fault Detection and Health Assessment.
  *The International Journal of Robotics Research*, 44(7), 1081-1092. https://doi.org/10.1177/02783649241305153
