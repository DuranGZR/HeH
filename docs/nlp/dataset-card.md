# HEH Türkçe CQU Seed Veri Kartı (`heh-tr-cqu-seed-v1`)

## Güncel sürüm — 30.11.2026 / W11-D54

Bu kart W7 seed'i ve W8 birleşik geliştirme korpusunu birlikte tanımlar; aşağıdaki
tarihli notlar tarihçedir. Güncel split **1.3.0**, ontology **1.1.0**, toplam **625**,
train/dev/test **437/94/94**. Üyelik/kaynak doğrulaması `split_by_group --check`
ile yapılır; D54 veri veya etiket değiştirmedi.

| Kimlik | SHA256 |
| --- | --- |
| Split manifest | `3278ea88edd072bae09c5c9a6581b21be63231a52dcd5024b8d375f681cb383d` |
| Ayrı üyelik kilidi | `4b433d9c6d36b45d1d1bddbc16bf82289a9e5d2dd45108c57acd2ff462619e80` |
| Kilitli geliştirme test dilimi | `48fe6e7cd4d0d6242517b3d65222a110699ce47484491511cf6b14e6d1d5e037` |

Provenance dağılımı: 483 `synthetic_curated`, 125 `asr_simulation`, 17
`handbook_example`. 96 OR, 100 NOT, 33 conflict ve 34 OOD sorgusu bulunur;
bu dilimler birbirini dışlamaz. ASR dosyasının 90 kaydı ile korpus genelindeki
125 ASR-simülasyon kaydı farklı sayımlardır. Fiziksel ses verisi değildir.

Altın etiketler parser tahmininden türetilmez; annotation handbook ve kayıt bazlı
gerekçeli incelemeler esas alınır. 50 attribute ve ardından 8 kategori/26 golden
özellik beklentisi düzeltmesinin önceki sürümleri korunur. Split üyeliği değişmedi.
Değişiklikler [attribute incelemesi](../quality/nlp-attribute-label-review.json)
ve [eğitim öncesi incelemede](../quality/pre-ml-label-review.json) kayıtlıdır.

625 sorgunun tamamı geliştirme/model karşılaştırmasında kullanıldı; bağımsız
nihai değerlendirme kümesi değildir. Sızıntı kontrolleri aile/skeleton ayrımını
doğrular; gerçek kullanıcı dağılımı veya tüm semantik benzerliklerin yokluğunu
kanıtlamaz. Ticaret kapsamına genel `mont` kategorisi de eklenmiştir; model
başlığı 21 ticaret kategorisi + `__unknown__` içerir. Demografik/aksan dağılımı
ve gerçek ASR temsil gücü ölçülmedi. Canlı sorgular otomatik dataset'e eklenmez.
Kaynak hakları sentetik yazım/provenance kaydına dayanır; ayrı açık veri lisansı
yayınlanmış gibi sunulmaz. Model/kullanıcı verisi dağıtımı bu adımın kapsamı değildir.

---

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
2. **Sentetik kaynak ve PII taraması:**
   - Hiçbir satır gerçek kullanıcı geçmişinden, web scraping çıktısından veya canlı sohbet logundan kopyalanmamıştır.
   - Validator her çalışmada Türk cep telefonu (`05xx`), TCKN (11 haneli doğrulama adayları), e-posta, IBAN (`TR..`), URL ve adres anahtar sözcüklerini tarar; tek bir eşleşmede **fail-fast** durur.
   - Bu heuristik tarama her PII türünün bulunacağı garantisi değildir; yeni veri
     kabulünde insan incelemesi ve provenance gerekir.

## 2. Kapsam ve Taksonomi

- **Vitrin Kategorileri (`5`):** `erkek_mont`, `bluetooth_kulaklik`, `spor_ayakkabi`, `laptop`, `cep_telefonu`
- **Uzun Kuyruk Kategorileri (`15`):** `oyuncu_koltugu`, `termos`, `kahve_makinesi`, `akilli_saat`, `kadin_mont`, `cocuk_mont`, `kosu_tisortu`, `sirt_cantasi`, `outdoor_bot`, `tablet`, `monitor`, `mekanik_klavye`, `robot_supurge`, `airfryer`, `cilt_bakim_kremi`
- **Özel Dilimler:** `any_of` (`VEYA` grupları), `not` (`olmasın` / `hariç` / `istemiyorum` / `değil`), sayı/fiyat sınırları vs. teknik birimler (`GB`, `TB`, `Hz`, `mAh`, `inç`, `litre`, `ml`), çelişkili sorgular (`ambiguous`) ve kapsam dışı OOD sorgular (`unsupported`).

## 3. Bilinen Kısıtlar ve Riskler

- **Fiziksel Cihaz Mikrofon Kaydı (`VERIFY_REQUIRED`):** W6 sonunda fiziksel iPhone/Android mikrofon koşumu henüz Windows geliştirme ortamı nedeniyle yapılmadığı için `asr_simulation` örnekleri mühendislik envanterine dayanır; gerçek cihaz kayıtları W8 D38 (`data/annotations/asr.jsonl`) turunda eklenecektir.
- **Bölünme (Split) Notu:** W7 `seed-v1.jsonl` başlangıç havuzudur; W8 D39 grup
  bölünmesi uygulandı, güncel 1.3.0 üyelik kilidi 437/94/94 olarak doğrulanır.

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
