# ADR-0005: W4+ NLP Yol Haritası, Kural Önceliği ve Dikey Dilim Önceliği

- **Tarih:** 2026-11-25 (W3 / D15)
- **Durum:** Accepted (`Gate-W3: PASS -> W4 Başlayabilir`)

---

## Bağlam ve Gerçek Problemler

W1–W3 sonunda HEH'in çekirdek platform riskleri (Trendyol 5 vitrin kategori URL mekaniği, Expo SDK 58 uyumu, monokrom tasarım sistemi, Zero-DB 1-RTT sözleşme mimarisi ve Alembic veri izolasyonu) doğrulanmış durumdadır. Bundan sonraki aşamada yanlış bir karar — örneğin doğrudan ham kullanıcı verisi olmadan ağır bir transformer modeli eğitmek ya da Türkçe sayı/olumsuzluk mantığını istatistiksel modele bırakmak — yüksek mühendislik maliyeti ve sessiz filtre hataları (`NOT -> positive` veya `"3000 altı" -> ">= 3000"`) doğurur.

---

## Değerlendirilen Alternatifler

1. **Doğrudan LLM API veya Pure Transformer İle Başlamak:** Gecikme (`p95`), API maliyeti, sondan eklemeli Türkçe olumsuzluk kapsam hatası ve tekrar üretilemezlik riski taşır.
2. **Önce Deterministik `M0` Baseline (W4) + Gerçek Mobil Metin/STT Dikey Dilimi (W5–W6) + Veri Temelli Hybrid `DistilBERTurk ONNX` (W7–W11):** İlk çalışan dikey dilimden gerçek ASR hata gözlemi toplar, kritik mantığı kurala kilitler ve yalnız ölçülen kazanç sağlarsa hafif CPU ONNX modelini `hybrid` moda geçirir.

---

## Karar ve Gerekçe

1. **W4 Sıralaması Kilitlendi:** `D16` (Türkçe NFC/İ/ı normalizasyon) -> `D17` (Decimal fiyat/birim parser) -> `D18` (sözlük/alias/vitrin router) -> `D19` (deterministik `AllOf`/`AnyOf`/`Not` & çelişki) -> `D20` (`200` golden smoke + `/search/parse` Zero-DB p95 `<= 200ms`).
2. **Kural Önceliği İlkesi:** Sayısal sınırlar, birimler ve mantıksal operatörler (`veya`, `olmasın`, `hariç`, `değil`) W9–W11'deki ML denemeleri dahil hiçbir aşamada model tahminine devredilmez (`rfc.md`).
3. **W5–W6 Öncelikli Ürün Doğrulaması:** Ağır ML eğitimi (`W9`) öncesinde `W5–W6` gerçek mobil metin ve ses (`STT`) dikey dilimi tamamlanarak gerçek cihaz ASR gürültüsü (`"cey bi el"`, `"em beden"`, sayı diktesi) toplanır.
4. **Üretim Güvenlik Ağı:** `NLP_MODE=rules` ve `enable_ml_reranker=False` bayrakları sayesinde model kapanırsa veya ONNX eşdeğerliği başarısız olursa sistem sıfır kesintiyle kurallı hatta döner.

---

## Ölçülecek Kapılar ve Geri Alma

- **Sonraki Kapı:** `GATE-M0` (`W4 / D20`): 200 golden sorguda kritik fiyat `F1 >= 0.98`, negation `>= 0.99`, zero-DB `/parse p95 <= 200ms`.
- **Geri alma:** `SearchIntentV2` şeması ve `TrendyolURLBuilder` adaptörü aynı kalır; parser implementasyonu `enable_ml_reranker` veya `nlp_mode` bayrağıyla anında değişir.

## İlgili Belgeler

- [rfc.md](../nlp/rfc.md)
- [nlp-data-policy.md](../privacy/nlp-data-policy.md)
- [w3-pre-nlp.md](../quality/w3-pre-nlp.md)
