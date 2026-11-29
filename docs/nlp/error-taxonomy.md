# D31 — Türkçe CQU Hata Taksonomisi (`Error Taxonomy`)

- **Tarih:** `2026-11-25` (W7 / D31)
- **Kullanım Alanları:** D33 Anotasyon Rehberi, D34 Validator Kuralları, W8 Benchmark Hata Analizi ve W9/W10 M0–M2 Kıyaslaması

---

## 1. Hata Sınıfları ve Önem Dereceleri

| Kod | Hata Sınıfı | Önem (`Severity`) | Tanım ve Türkçe Örnek | Tespit Sinyali / Kabul Kapısı | Sorumlu Önlem Katmanı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `ERR-NEG-01` | **Negation Scope Leak (Hariç Tutma Sızıntısı)** | `P0-Critical` | `"Nike olmasın"` veya `"Nike, Puma olmasın"` sorgusunda markanın pozitif `applied_filters` veya fallback `q=` parametresine sızması. | `Zero Negation -> Applied Filter Leak == True`; `Negation Acc >= 0.99`; URL içinde negatif terim olmaması. | `M0 logic.py` + `url_builder._strip_unsupported_negations` |
| `ERR-PRC-01` | **Price Bound Error (Fiyat Sınırı / Yön Hatası)** | `P0-Critical` | `"2000 üstü"` ifadesinin `0-2000` (`lte`) yapılması, `"20-30 bin"` aralığının `20-30000` okunması veya `min > max`. | `Critical Price F1 >= 0.98`; `Decimal` karşılaştırma doğrulaması. | `M0 numbers.py` + Domain `PriceValue` |
| `ERR-PRC-02` | **Price vs. Unit / Model Confusion** | `P0-Critical` | `"iPhone 15"`, `"16 GB RAM"`, `"42 numara"` veya `"30 saat şarj"` içindeki sayının fiyat aralığına veya yanlış slota atanması. | `Measurement F1` & `ProtectedSpan` birim testleri; model koruma regresyonları. | `M0 normalize.py` + `numbers.py` |
| `ERR-HAL-01` | **Implicit / Unsupported Hallucination** | `P0-Critical` | Kullanıcı söylemediği halde `"ucuz"` kelimesinden fiyat sınırı uydurmak veya `"mont"` kelimesine otomatik `"erkek"` cinsiyeti/span'sız nitelik eklemek. | Span doğrulayıcı (`query[start:end] == surface`); `explicit` alanı denetimi. | `D33 Handbook` + `D34 validate_annotations.py` + `W10 Constraint Merger` |
| `ERR-PII-01` | **PII / Hassas Veri Sızıntısı** | `P0-Critical` | Telefon numarası (`05xx`), TCKN, IBAN, e-posta veya açık adres içeren örneklerin seed/train JSONL içine girmesi. | Validator regex/heuristic `PII` fail-fast reddi (`0` tolerans). | `D34 validate_annotations.py` |
| `ERR-LOG-01` | **OR-Group Flattening (VEYA Düzleştirme)** | `P1-Major` | `"Sony veya JBL"` ifadesini `brand=sony AND brand=jbl` (boş kesişim) yapmak veya `ConstraintGroup("any_of")` bağlantısını kaybetmek. | `Brand OR-Group F1`; AST `logic_groups` bütünlük kontrolü. | `M0 logic.py` + Frontend `criteriaAst.ts` |
| `ERR-ASR-01` | **ASR Phonetic / Spoken Numeric Drift** | `P1-Major` | Sesli dikteden gelen `"nayk"`, `"cey bi el"`, `"şayomi"`, `"iki buçuk bin"`, `"3000 te le"`, `"em beden"` çıktılarının tanınmaması. | D29 `asr_aliases.yaml` kuralları + W8 `asr.jsonl` gerçek ses kırılımı. | `asr_aliases.yaml` + `D33` + `D38 asr.jsonl` |
| `ERR-HOM-01` | **Türkçe Eşsesli & Kök Çakışması** | `P1-Major` | `"Mavi"` (marka vs renk), `"el beden"` (beden vs `"el kremi"`), `"samsun"` (şehir vs Samsung), `"beyaz altın"` vs elektronik/aksesuar başlık adları (`"iPhone 15 kılıfı"`). | `color_ambiguous` kuralı, `_ACCESSORY_HEAD_NOUN_PATTERN`, Türkçe token sınırları. | `M0 entities.py` + `D35 Edge Case` havuzu |
| `ERR-OOD-01` | **OOD Over-Trigger / Under-Trigger** | `P1-Major` | `"hava nasıl"` gibi sohbete ürün filtresi çıkarmak (under-trigger) veya geçerli uzun kuyruk `"kamp termosu"` sorgusunu gereksiz OOD sanmak (over-trigger). | `OOD Accuracy >= 0.95`; vitrin + long-tail ayırımı. | `M0 logic.py` + `W9 M1/M2` OOD sınıflandırıcısı |
| `ERR-SPN-01` | **Span Offset / Overlap Boundary Slip** | `P2-Minor` | Anotasyon JSONL içinde sondan eklemeli Türkçe eklerin (`"kulaklığı"`, `"monttan"`) veya bitişik birimlerin (`"2.500TL"`) karakter indeksinin 1 karakter kayması ya da üst üste binmesi. | Exact substring slice assertion (`text[start:end] == surface`) + overlap detector. | `D33 Handbook` + `D34 validate_annotations.py` |

---

## 2. Hata Öncelik Politikası (`Gate-NLP-A` -> `Gate-NLP-D`)

- **`P0-Critical` hatası barındıran hiçbir kural, anotasyon batch'i veya ML adayı Gate aşamasından geçemez.**
- `P1-Major` hataları W7'de anotasyon kurallarıyla etiketlenir, W8'de `split_by_group.py` ile sızıntısız ayrılmış test diliminde ölçülür.
- `P2-Minor` span hizalama hataları W9'daki Türkçe subword BIO/BILOU (`-100` maskeleme) eğitimi öncesi D34 validator tarafından sıfırlanır.
