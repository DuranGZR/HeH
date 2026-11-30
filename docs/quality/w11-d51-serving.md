# W11 / D51 — ONNX adapter ve model registry

Tarih: 30.11.2026. **Yerel yazılım kabulü PASS.** D51 henüz push/uzak CI görmedi.
Ürün M0 kullanır; W11 haftalık gate ve ML rollout kabulü açık kalır.

`application/query_understanding.py` ortak parse portunu tanımlar; mevcut
arama servisi bu port üzerinden aynı M0 adapter'ını kullanır. `services/model_registry.py`
ADR-0007'nin tek FP32 adayının manifest hash'ini kaynak kodda sabitler. Manifest
doğrulanmadan içindeki hash'lere güvenilmez; checkpoint, BIO label sırası, 128 token
limiti ve graph I/O sözleşmesi kontrol edilir. Model/tokenizer dosyaları bundle
dışına çıkamaz; boyutları sınırlıdır ve SHA256 ile doğrulanır. ORT ve tokenizer
doğrulanan byte'lardan açılır; ikinci dosya okuması, dış ağırlık ve ağ indirmesi yoktur.

Registry eşzamanlı çağrılarda tek CPU session açar. Başarısız yükleme aynı registry'de
tekrarlanmaz; kontrollü yeniden deneme için yeni instance gerekir. Eksik native
bağımlılık, bozuk model/tokenizer, inference veya aday doğrulama hatasında adapter
M0 sonucunu korur. Hata durumu yalnız `model_unavailable` / `inference_error` olur;
sorgu, dosya yolu ve exception mesajı loglanmaz.

`infrastructure/nlp/adapters/onnx.py` içinde `rules` modu modeli yüklemez;
`onnx`, `hybrid`, `shadow` adları bu D51 harness'inde **inceleme amaçlı** çalışır.
Üçü de D46'nın kural kilitli aday grafiğini üretir; ML kategori/OOD/span tahmini
aktif kriter veya provider filtresi olmaz. `parse()` M0 sonucunu, `analyze()` ayrıca
inceleme grafiğini/fallback durumunu verir. D52 sözleşmesi ve D53 zaman sınırlı
shadow uygulaması tamamlanana kadar bu adapter API request yoluna bağlanmaz.
`HEH_NLP_MODE=rules` kısıtı korunur; timeout garantisi bu adımın sonucu değildir.

## Doğrulama

- **273 backend unit testi PASS**, bunun 22'si D51: dört mod/M0 eşliği, eksik/bozuk
  üç artifact, onaysız manifest ve path escape, native load/inference hataları,
  yanlış checkpoint/query, eşzamanlı session, gerçek küçük ONNX graph, dinamik
  uzunluk, Unicode offset/BIO, NaN/Inf/yanlış şekil ve truncation reddi.
- Ayrı subprocess import guard'ı API/serving import'larında `torch`, `transformers`
  ve eğitim paketi `heh_nlp` yüklenmesini yasaklar. ORT import'u da lazy'dir.
- Ruff format/lint, strict Mypy, OpenAPI/TypeScript parity, split üyelik/kaynak
  kontrolü ve provider evidence doğrulaması PASS. Veri/gold etiketleri değişmedi.
- Gerçek seçilmiş FP32 bundle ile **625 ham + 625 normalize** girdide span/BIO
  ve raw score eski offline ORT runtime'ıyla birebir aynı; maksimum score farkı **0**.
  Adapter replay'inde **625/625 M0 grafiği aynı**, fallback 0.
  [Hash ve sonuç JSON'u](w11-d51-serving.json). Bunlar geliştirme sorgularıdır.
- Güncel Docker image build PASS. Linux CPU'da gerçek bundle read-only mount,
  ağ erişimi kapalı ve UID 10001 ile çalıştı; model grafiği üretildi, Torch ve
  Transformers ne kurulu ne yüklü. Ağırlıklar imaja kopyalanmadı. Test konteyneri kaldırıldı.
- Kilitli inference extra dahil runtime bağımlılık taraması: **0 bilinen bulgu**.
  CI backend işi inference extra kurar ve gerçek küçük ONNX testini de çalıştırır;
  D51'in bu CI değişikliği henüz uzakta koşturulmadı.

## Açık kabul

D52 API model versiyonu/provenance entegrasyonu sıradaki iştir. D53 120ms timeout,
shadow kill switch ve uçtan uca gecikme; D54 izleme/rollback; D55 üretim gate'i
tamam değildir. Bu adım Windows ve Linux amd64 CPU ile sınırlıdır; fiziksel
iOS/Android, bağımsız NLP değerlendirmesi ve canlı provider kabulü `VERIFY_REQUIRED`,
yayın kapısı `BLOCKED` kalır. Eğitim, bağımsız doğruluk veya ürün kalite artışı
bu serving eşliğiyle kanıtlanmış sayılmaz.
