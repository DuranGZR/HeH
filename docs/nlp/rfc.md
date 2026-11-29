# HEH Türkçe Commerce Query Understanding (CQU) — Tasarım RFC'si (`D14`)

- **Tarih:** 2026-11-25 (W3 / D14)
- **Kapsam:** W4–W11 Türkçe NLP altyapısı, taksonomi ayrımı ve değerlendirme sözleşmesi
- **Kod Karşılığı:** [taxonomy.py](../../backend/src/heh_api/domain/taxonomy.py), [search_intent.py](../../backend/src/heh_api/domain/search_intent.py)

---

## 1. Problem Tanımı ve Ürün Sınırı

HEH bir genel sohbet botu değildir; doğal Türkçe ürün tarifini (`"3 bin altı Sony veya JBL siyah kulaklık, beyaz olmasın"`) deterministik, düzenlenebilir **`SearchIntentV2` AST** yapısına dönüştüren bir **Turkish Commerce Query Understanding (CQU)** motorudur.

- **Motorun Yaptığı:** Normalizasyon, birim/sayı ayrıştırma, varlık & kategori çıkarımı, `AllOf`/`AnyOf`/`Not` kapsam kurulumu, çelişki ve muğlaklık (`abstain`) tespiti.
- **Motorun ASLA Yapmadığı:** Trendyol ürün stoğu/fiyatı kazımak, ürün önerisi uydurmak veya mağaza filtre ID'si (`wc`, `wb`, `wcl`, `vr`) sentezlemek. URL eşleme sorumluluğu bütünüyle aşağı akıştaki immutable `MappingSnapshot` + `TrendyolURLBuilder` katmanındadır.

---

## 2. Sağlayıcıdan Bağımsız Kategori Ontolojisi (`taxonomy.py`)

`OntologyCategoryNode` düğümleri Trendyol iç kimliklerini (`118`, `108626`, `109`) **kesinlikle barındırmaz**:

| `ontology_id` | `canonical_key` | Alan (`domain`) | Beden Sistemi | İzinli Slotlar |
| :--- | :--- | :--- | :--- | :--- |
| `apparel.outerwear.mens_coat` | `erkek_mont` | `apparel` | `clothing` (`M`, `L`...) | `brand`, `color`, `size`, `gender`, `price`, `material`, `attribute` |
| `electronics.audio.bluetooth_headphones` | `bluetooth_kulaklik` | `electronics` | `none` | `brand`, `color`, `price`, `model`, `attribute` |
| `footwear.athletic.sneakers` | `spor_ayakkabi` | `footwear` | `footwear` (`42`...) | `brand`, `color`, `size`, `gender`, `price`, `attribute` |
| `electronics.computing.laptop` | `laptop` | `electronics` | `none` | `brand`, `color`, `price`, `model`, `attribute` |
| `electronics.mobile.smartphone` | `cep_telefonu` | `electronics` | `none` | `brand`, `color`, `price`, `model`, `attribute` |

Çoklu pazar yeri eklendiğinde her sağlayıcı kendi `MappingSnapshot` katmanında `ontology_id` ile eşleşir; NLP etiket şeması ve eğitim seti değişmez.

---

## 3. İki Katmanlı Hibrit Çıkarım ve Kural Kilidi

1. **Her Zaman Deterministik Kurallar (`M0` — W4):**
   - Unicode NFC + Türkçe locale case folding (`İ -> i`, `I -> ı` korunumu).
   - Decimal parasal aralık (`<` vs `<=` vs `[a,b]`, `bin`, `2.500`, `20-30 bin`) + ölçü birimleri (`GB`, `kg`, `saat`, `inç`, model numarası ayrımı `iPhone 13`, `S24`).
   - Boolean & Negation kapsamı (`AllOf`, `AnyOf` `"veya"/"ya da"`, `Not` `"olmasın"/"hariç"/"değil"`). **Hiçbir ML modeli fiyat sınırını veya `NOT` kutbunu tersine çeviremez.**
2. **Daraltılmış ML Rolü (`W9–W11`, `ONNX INT8/FP16`):**
   - Yalnız sözlük/kural motorunun yakalayamadığı açık uçlu ürün tipi, marka adayı, attribute ve OOD sınıflandırması önerir (`provenance = "ml_candidate"`).
   - Üretim FastAPI konteynerine PyTorch/Transformers sokulmaz; ONNX Runtime hata verirse `NLP_MODE=rules` fallback ile devam eder.

---

## 4. Dört Ayrı Başarı Metriği

Bu dört metrik hiçbir raporda tek "AI accuracy" yüzdesinde birleştirilmez:

1. **NLP Anlama Kalitesi:** Slot F1, kritik fiyat F1 (`>= 0.98`), zorunlu `NOT` doğruluğu (`>= 0.99`), OOD abstention.
2. **Halüsinasyon Oranı:** Kullanıcı söylemeden uydurulmuş kısıt oranı.
3. **Provider URL Eşleme Kalitesi:** `applied_filters` / `query_only` / `unsupported` doğruluk ve dürüstlüğü.
4. **Ürün Kullanılabilirliği:** Gerçek cihaz STT hata toleransı, ilk düzeltme oranı, haricî aramaya geçiş başarısı.

---

## 5. Sürümlenme ve Data Leakage Önlemi

- AST şeması (`2.0.0`), parser kuralları, ontoloji, dataset ve `MappingSnapshot` (`2026.11.25.1`) ayrı sürümlenir.
- Train/dev/test ayrımı rastgele satır bölme ile değil, şablon/parafraz/marka ailesi grubuna göre (`group-split`) yapılır (`W8` gate).
