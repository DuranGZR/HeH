# D31 — Türkçe CQU NLP Görev Tanımı ve Kural / ML Sınır Şartnamesi

- **Tarih:** `2026-11-25` (W7 / D31)
- **Hedef Sürüm:** `SearchIntentV2` (`schema_version = "2.0.0"`), `ontology_version = "1.0.0"`
- **Referanslar:** [rfc.md](rfc.md), [search_intent.py](../../backend/src/heh_api/domain/search_intent.py), [taxonomy.py](../../backend/src/heh_api/domain/taxonomy.py), [asr-error-inventory.md](asr-error-inventory.md)

---

## 1. Görev Özeti: Türkçe Commerce Query Understanding (CQU)

HEH NLP motoru serbest Türkçe yazılı veya sesli (STT/ASR) ürün arama sorgularını **üretken sohbet cevabı üretmeden** doğrulanabilir, düzenlenebilir tipli bir AST yapısına (`SearchIntentV2`) dönüştürür:

1. **Tek Sorumluluk:** Ham sorgu -> normalize metin + ontoloji kategorisi (`category_key` / `ontology_id`) + tipli ölçüt düğümleri (`SearchCriterionNode`) + mantıksal grup ağacı (`ConstraintGroup`: `all_of`, `any_of`, `not`) + güven durumu (`high`, `review_required`, `abstain`).
2. **Sağlayıcı İzolasyonu:** NLP katmanı hiçbir zaman Trendyol kimliği (`wc=118`, `wb=795`, `wcl=14`, `-x-` URL slug'ı) bilmez ve üretmez. Tüm URL eşlemesi deterministik `MappingSnapshot` + `TrendyolURLBuilder` katmanındadır.

---

## 2. Kural (`M0`) vs. ML (`W9+` M1 / DistilBERTurk) Kesin Sınır Sözleşmesi

| Bileşen / Karar Alanı | Sorumlu Katman | ML Yetkisi | Gerekçe ve Koruma İnvariantı |
| :--- | :--- | :--- | :--- |
| **Türkçe Normalizasyon (`İ->i`, `I->ı`, NFC, kontrol karakter temizliği)** | **Yalnız Kural (`M0`)** | Yok (`FORBIDDEN`) | Türkçe locale case folding deterministik olmak zorundadır (`normalize.py`). |
| **ASR Fonetik & Konuşma Sayısı Ön-Temizliği (`asr_aliases.yaml`)** | **Yalnız Kural (`M0`)** | Yok (`FORBIDDEN`) | Kelime sınırıyla izlenebilir sözlük normalizasyonu; ham ekran metni bozulmaz (`raw_display`). |
| **Parasal Aralıklar ve Sayı/Birim Ayrımı (`lt/lte/gt/gte/between`, `TL`, `bin`, `buçuk`, `GB`, `mAh`, `inç`)** | **Yalnız Kural (`M0`)** | Yok (`FORBIDDEN`) | `Decimal` kesinliği (`2.500` vs `2,5`, `20-30 bin`, `42 numara` vs `42 TL`); ML modelinin fiyat sınırı değiştirmesi veya uydurması yasaktır (`Critical Price F1 >= 0.98`). |
| **Model Numarası Koruması (`iPhone 15`, `S24`, `WH-1000XM5`, `RTX 4060`)** | **Yalnız Kural (`M0`)** | Yok (`FORBIDDEN`) | Model içindeki sayılar asla fiyat veya beden slotuna dönüşemez (`ProtectedSpan`). |
| **Boolean Mantığı ve Negation Kapsamı (`all_of`, `any_of`, `not`; `olmasın`, `hariç`, `değil`, `istemiyorum`)** | **Yalnız Kural (`M0`)** | Yok (`FORBIDDEN`) | ML hiçbir koşulda `polarity` (`positive` <-> `negative`) veya `operator="not_in"` kapsamını tersine çeviremez. Negatif kriter asla `applied_filters`'a terfi etmez. |
| **Bilinmeyen / Açık Uçlu Kategori ve Uzun Kuyruk Ürün Tipi Tespiti** | **ML Adayı (`W9+`, M0 Fallback sonrası)** | Öneri (`ml_candidate`) | Kural sözlüğünün (`aliases.v1.yaml`) dışında kalan niş/uzun kuyruk ürün tiplerini (`oyuncu koltuğu`, `espresso öğütücü`) veya bileşik ürün ifadelerini çıkarır. |
| **Sözlük Dışı Marka / Özellik / Nitelik Span Çıkarımı** | **ML Adayı (`W9+`)** | Öneri (`ml_candidate`) | Her `ml_candidate` düğümü ham veya normalize sorguda geçerli `span_start..span_end` karakter dilimine (`source_span`) tutturulmalıdır; sıfır halüsinasyon. |
| **Kapsam Dışı (OOD) / Sohbet / Çoklu Çelişki Tespiti** | **Kural Kilidi + ML Skorlaması** | Yardımcı Sinyal (`abstain` tavsiyesi) | Hava durumu, saat kaç, döviz kuru gibi ticaret dışı sorgular veya çelişkili cinsiyet/beden/negasyon istekleri `abstain` + açık uyarı üretir. |

### Temel Güvenlik İlkesi (`W10` Constraint Builder İnvariantı)
1. **ML Kuralı Ezemez:** Kural motoru (`M0`) bir span için `price`, `size` veya `not_in` (`polarity="negative"`) ürettiyse, ML çıktısı o span üzerinde asla üstüne yazamaz.
2. **Varsayım Yasağı (`No Assumptions`):** Kullanıcı `"mont"` dediğinde metinde `"erkek"` veya `"kadın"` geçmiyorsa ML veya kural **cinsiyet uydurmaz**; metinde olmayan bütçe, renk veya marka eklenmez (`explicit=True` gereklidir).
3. **Eşleşemeyen Kısıt Şeffaflığı:** Sağlayıcı tarafında filtresi olmayan kriter (`material`, `not_in`, `measurement`) AST'tan silinmez; `QUERY_ONLY` veya `UNSUPPORTED` olarak kullanıcıya gösterilir.

---

## 3. En Az 20 Olumlu / Olumsuz Kural–ML Sınır Örneği (`24` Doğrulanmış Referans Örnek)

### 3A. Olumlu Sınır Örnekleri (Kurallar & İzinli ML Adayı Kapsamı)

| ID | Türkçe Sorgu / Transkript | Doğru Sorumlu Katman | Beklenen AST Çıktısı | Sınır Gerekçesi |
| :--- | :--- | :--- | :--- | :--- |
| `TD-POS-01` | `"3000 altı siyah M erkek mont"` | M0 Kurallar | `erkek_mont`, `price<=3000`, `siyah`, `m`, `high` | Sayı, fiyat ve vitrin sözlüğü deterministik; ML gereksiz. |
| `TD-POS-02` | `"Sony veya JBL kablosuz kulaklık 2500 TL altı"` | M0 Kurallar | `bluetooth_kulaklik`, `brand in (sony, jbl) [any_of]`, `price<=2500` | `veya` bağlacıyla `OR` grubu kural kilidindedir. |
| `TD-POS-03` | `"Nike, Puma veya Adidas olmasın 42 numara spor ayakkabı"` | M0 Kurallar | `spor_ayakkabi`, `size=42`, `brand not_in (nike, puma, adidas)` | Sağdan sola geçişli Türkçe negation kapsamı deterministik (`NOT`). |
| `TD-POS-04` | `"16 GB RAM 20-30 bin arası Asus veya Lenovo laptop"` | M0 Kurallar | `laptop`, `unit=16 GB`, `price=[20000,30000]`, `brand in (asus, lenovo)` | `16` birim korumalı (`GB`), `20-30 bin` `TRY` fiyat aralığıdır. |
| `TD-POS-05` | `"iPhone 15 kılıf değil 35000 altı cep telefonu"` | M0 Kurallar | `cep_telefonu`, `model=iPhone 15`, `price<=35000` | `iPhone 15` model numarasıdır; `15` asla fiyata veya bedene kaçmaz. |
| `TD-POS-06` | `"iki buçuk bin te le altı cey bi el kulaklık"` | M0 ASR + Kurallar | `bluetooth_kulaklik`, `jbl`, `price<=2500` (`input_source="voice"`) | W6 ASR fonetik/para normalizasyonu izlenebilir kuraldadır (`asr_aliases.yaml`). |
| `TD-POS-07` | `"nayk olmasın el beden siyah mont"` | M0 ASR + Kurallar | `erkek_mont` (veya `mont`), `size=L`, `color=siyah`, `brand not_in (nike)` | `"nayk"->"nike"`, `"el beden"->"l beden"`; negation korunur, URL `q=` içine sızmaz. |
| `TD-POS-08` | `"5000 altı bel destekli fileli bilgisayar sandalyesi"` | M0 Fiyat + ML Adayı | `price<=5000` (M0), `category/attribute` adayları (`ml_candidate`) | Fiyatı kesin M0 kilidi alır; `"bel destekli fileli"` + nadir ürün tipi ML adayıdır. |
| `TD-POS-09` | `"en az 5000 mAh şarjlı cep telefonu 15 bin üstü"` | M0 Kurallar | `cep_telefonu`, `unit=5000 mAh`, `price>=15000` | Büyüklük birimi (`mAh`) fiyattan izole kalır. |
| `TD-POS-10` | `"144 Hz IPS panel 27 inç monitör 8 bin altı"` | M0 Sayı/Fiyat + ML Adayı | `price<=8000` (M0), `144 Hz` & `27 inç` (M0), `"IPS panel"` & `"monitör"` (ML/Uzun Kuyruk) | Uzun kuyruk kategorisi ve panel niteliği ML ile zenginleşir; fiyat & birimler kuralla kilitlenir. |
| `TD-POS-11` | `"kamp için 1.5 litre paslanmaz çelik termos"` | M0 Sayı/Sözlük + ML Adayı | `termos` (`long_tail`), `unit=1.5 litre`, `paslanmaz çelik` (`ml_candidate`) | Uzun kuyruk kategoride materyal/kullanım alanı çıkarımı açık uçludur. |
| `TD-POS-12` | `"M veya L beden lacivert parka"` | M0 Kurallar | `size in (m, l) [any_of]`, `color=lacivert`, `parka->erkek_mont? review_required` | Alternatif beden `any_of` olarak temsil edilir; `veya` çelişki sayılmaz. |

### 3B. Olumsuz / Reddedilen / Abstain Sınır Örnekleri (ML Müdahale Yasağı veya Dışlama)

| ID | Türkçe Sorgu / Hatalı Aday | Hedef Karar | Beklenen Sistem Davranışı | Sınır İhlali / Neden Yasak |
| :--- | :--- | :--- | :--- | :--- |
| `TD-NEG-01` | `"nike olmasın siyah spor ayakkabı"` | **Negatif Kısıt Yükseltme Yasağı** | `brand not_in (nike)` -> `UNSUPPORTED` (`ConstraintGroup(not)`) | ML veya URL builder `"nike"` markasını asla pozitif `wb=` filtresine koyamaz. |
| `TD-NEG-02` | `"hava nasıl bugün istanbulda"` | **OOD Abstain** | `intent_type="unsupported"`, `confidence_state="abstain"`, 0 sahte filtre | Ticaret dışı sorguya ürün kategorisi uydurmak kesin yasaktır. |
| `TD-NEG-03` | `"beni mutlu edecek bir şey öner"` | **OOD Abstain** | `intent_type="unsupported"`, `confidence_state="abstain"` | Belirsiz/duygusal sohbette ürün/marka halüsinasyonu yasaktır. |
| `TD-NEG-04` | `"erkek mont kadın olmasın..."` vs `"siyah ve beyaz olmayan?"` yerine: `"siyah hem beyaz tek renk mont"` / `"S ve XL beden mont"` | **Mantıksal Çelişki (`Conflict`)** | `has_conflict=True`, `confidence_state="abstain"`, uyarı mesajı | Aynı tek-seçimli slotta (`size`) `veya` olmadan iki değer çelişir; sistem sessizce birini seçmez. |
| `TD-NEG-05` | `"ucuz güzel bir telefon"` | **Ölçüt Uydurma Yasağı** | `cep_telefonu` (`review_required`), `price=None` | `"ucuz"` özneldir; ML kafasına göre `0-5000 TL` fiyat sınırı üretemez. |
| `TD-NEG-06` | `"şık bir mont"` | **Cinsiyet Halüsinasyonu Yasağı** | `category_key` tek başına `"erkek_mont"`'a kilitlenmez / `gender` eklenmez (`review_required`) | Metinde `"erkek"` / `"kadın"` / `"çocuk"` geçmeden cinsiyet varsayımı yapılmaz. |
| `TD-NEG-07` | `"3 bin civarı kulaklık"` | **Modality Farkı (Esnek Tercih vs Katı Sınır)** | `confidence_state="review_required"` (belirsiz bütçe, `modality="should"`) | `"3 bin civarı"` ifadesi `"3 bin altı"` ile karıştırılıp katı `0-3000` tavanına kilitlenmez. |
| `TD-NEG-08` | `"1500-500 TL arası ayakkabı"` | **Geçersiz Sayısal Sınır (`min > max`)** | Domain `PriceValue` validasyonu reddeder / uyarı (`has_conflict=True`) | Alt sınır üst sınırdan büyükse sessiz takas yerine güvenli çelişki uyarısı verilir. |
| `TD-NEG-09` | `"Mavi siyah M beden erkek mont"` | **Marka / Renk Eşsesli Ayrımı (`Mavi`)** | `"Mavi"` marka (`brand=mavi`) ve `"siyah"` renk (`color=siyah`), yanındaki ürünle uyumlu | `"Mavi"` kelimesi başka renk varken marka olarak çözülür; iki renk çakışması sanılmaz. |
| `TD-NEG-10` | `"4000 üstü 2000 altı kulaklık"` | **Tutarsız Fiyat Aralığı** | `has_conflict=True`, `confidence_state="abstain"` | Boş aralık (`min=4000 > max=2000`) üretecek ML/kural birleşimi engellenir. |
| `TD-NEG-11` | `"0532 555 44 33 numaralı kargo için ayakkabı"` | **PII Güvenliği & Sayı Koruması** | Telefon numarası PII taramasında yakalanır; asla eğitim setine/AST fiyatına girmez | Kişisel verilerin dataset veya fiyat filtresine sızması fail-fast engellenir. |
| `TD-NEG-12` | `"mont"` (`tek kelime`) -> ML `color="siyah"` önerirse | **Span'sız ML Önerisi Reddi** | `span_start/end` metinde eşleşmeyen `ml_candidate` merge aşamasında düşürülür | Kaynak metinde fiziksel span karşılığı olmayan hiçbir kriter AST'a giremez. |
