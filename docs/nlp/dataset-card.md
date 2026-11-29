# HEH Türkçe CQU Seed Veri Kartı (`heh-tr-cqu-seed-v1`)

29.11 W9 hazırlık incelemesi: sekiz açık mont/kaban kategorisi eklendi, golden'da
26 açık özellik beklentisi rehberle hizalandı. Önceki veri korunur; kayıt bazında
inceleme `docs/quality/pre-ml-label-review.json` içindedir. Split 1.3.0 ve ayrı
üyelik kilidi kullanılır; üyelikler 437/94/94 olarak korundu. Önceki tarihli hash
ve skorlar tarihçedir; güncel değerler manifestlerde ve `nlp-w8-gate.md` içindedir.

29.11.2026 güncellemesi: korpusun 50 kaydında kategori içine gömülmüş açık
niteleyiciler ayrı attribute span'lerine ayrıldı; sorgular ve split üyelikleri
değişmedi (437/94/94). Split manifest sürümü 1.2.0. Eski kaynak ve manifestler
`data/{annotations,manifests}/archive/v1.1-pre-attribute-review/` altında korundu.
İnceleme kaydı: `docs/quality/nlp-attribute-label-review.json`.
625 sorgu ve S01'in 72 sorgusu geliştirme/regresyon verisidir; nihai bağımsız
kabul kümesi değildir. Fiziksel ASR ve provider kapıları açık kalır.

- **Veri Seti Kimliği:** `heh-tr-cqu-seed-v1`
- **Tarih:** `2026-11-25` (W7 / D34–D35 `Gate-NLP-A`)
- **Dosya Yolu:** [`data/annotations/seed-v1.jsonl`](../../data/annotations/seed-v1.jsonl)
- **Manifest Çıktısı:** [`data/manifests/w7-seed-manifest.json`](../../data/manifests/w7-seed-manifest.json)
- **Doğrulama Aracı:** [`backend/scripts/nlp/validate_annotations.py`](../../backend/scripts/nlp/validate_annotations.py)

---

## 1. Veri Kaynağı ve Gizlilik İlkeleri

1. **Kaynak Türü (`provenance`):**
   - `synthetic_curated`: El ile tasarlanmış Türkçe e-ticaret arama kalıpları.
   - `asr_simulation`: W6 sesli arama hata envanterine ([asr-error-inventory.md](asr-error-inventory.md)) dayanan fonetik, konuşma sayısı ve para birimi bozulma senaryoları.
   - `handbook_example`: [handbook.md](../../data/annotations/handbook.md) içindeki standart referans örnekleri.
2. **Sıfır Kişisel Veri (PII) & Sıfır Kazınmış Kullanıcı Verisi:**
   - Hiçbir satır gerçek kullanıcı geçmişinden, web scraping çıktısından veya canlı sohbet logundan kopyalanmamıştır.
   - Validator her çalışmada Türk cep telefonu (`05xx`), TCKN (11 haneli doğrulama adayları), e-posta, IBAN (`TR..`), URL ve adres anahtar sözcüklerini tarar; tek bir eşleşmede **fail-fast** durur.

## 2. Kapsam ve Taksonomi

- **Vitrin Kategorileri (`5`):** `erkek_mont`, `bluetooth_kulaklik`, `spor_ayakkabi`, `laptop`, `cep_telefonu`
- **Uzun Kuyruk Kategorileri (`15`):** `oyuncu_koltugu`, `termos`, `kahve_makinesi`, `akilli_saat`, `kadin_mont`, `cocuk_mont`, `kosu_tisortu`, `sirt_cantasi`, `outdoor_bot`, `tablet`, `monitor`, `mekanik_klavye`, `robot_supurge`, `airfryer`, `cilt_bakim_kremi`
- **Özel Dilimler:** `any_of` (`VEYA` grupları), `not` (`olmasın` / `hariç` / `istemiyorum` / `değil`), sayı/fiyat sınırları vs. teknik birimler (`GB`, `TB`, `Hz`, `mAh`, `inç`, `litre`, `ml`), çelişkili sorgular (`ambiguous`) ve kapsam dışı OOD sorgular (`unsupported`).

## 3. Bilinen Kısıtlar ve Riskler

- **Fiziksel Cihaz Mikrofon Kaydı (`VERIFY_REQUIRED`):** W6 sonunda fiziksel iPhone/Android mikrofon koşumu henüz Windows geliştirme ortamı nedeniyle yapılmadığı için `asr_simulation` örnekleri mühendislik envanterine dayanır; gerçek cihaz kayıtları W8 D38 (`data/annotations/asr.jsonl`) turunda eklenecektir.
- **Bölünme (Split) Notu:** W7 `seed-v1.jsonl` dondurulmuş başlangıç havuzudur; train/dev/test ayrımı W8 D39'da `split_by_group.py` (paraphrase/template ailesi bazlı grup bölünmesi) ile sızıntısız yapılacaktır.

## 4. Otomatik Doğrulama Komutu

```powershell
Set-Location 'c:\Users\duran\Desktop\HEH\backend'
uv run python scripts/nlp/validate_annotations.py ..\data\annotations\seed-v1.jsonl --manifest ..\data\manifests\w7-seed-manifest.json
```

---

## 5. W8 (`D36–D40`) Veri Genişletme ve Grup Bölünmesi (`splits-v1.json`)

- **Toplam W7 + W8 Korpusu (`625` benzersiz Türkçe sorgu):**
  - [`data/annotations/seed-v1.jsonl`](../../data/annotations/seed-v1.jsonl) (`250` dondurulmuş W7 çekirdeği)
  - [`data/seed/natural-v2.jsonl`](../../data/seed/natural-v2.jsonl) (`165` günlük doğal Türkçe metin + yazım hatası + uzun kuyruk + aksesuar/OOD örneği)
  - [`data/annotations/round2.jsonl`](../../data/annotations/round2.jsonl) (`120` çoklu `AND/OR/NOT`, materyal dışlama, aralık sınırı ve çelişki örneği)
  - [`data/annotations/asr.jsonl`](../../data/annotations/asr.jsonl) (`90` sesli dikte/ASR fonetik + belirsiz dil + eşsesli tuzak örneği; fiziksel cihaz kaydı gelene kadar `VERIFY_REQUIRED` etiketli)
- **Birleşik Manifest & Bölünme Kanıtları:**
  - [`data/manifests/w8-corpus-manifest.json`](../../data/manifests/w8-corpus-manifest.json)
  - [`data/manifests/splits-v1.json`](../../data/manifests/splits-v1.json) (`70/15/15`: `train=437`, `dev=94`, `test=94`; W4 altın sorgu sızıntısı ve çapraz şablon sızıntısı = `0`)
  - [`docs/quality/nlp-w8-gate.md`](../quality/nlp-w8-gate.md) (Dondurulmuş `M0` tam referans raporu)

```powershell
Set-Location 'c:\Users\duran\Desktop\HEH\backend'
uv run python -m scripts.nlp.validate_annotations ..\data\annotations\seed-v1.jsonl ..\data\seed\natural-v2.jsonl ..\data\annotations\round2.jsonl ..\data\annotations\asr.jsonl --min-records 600
uv run python -m scripts.nlp.split_by_group --check
uv run python -m scripts.nlp.evaluate
```
