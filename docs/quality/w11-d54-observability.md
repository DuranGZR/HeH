# W11 / D54 — İzleme, kartlar ve M0 rollback

Tarih: 30.11.2026. **Yerel yazılım/dokümantasyon kabulü PASS.** W11/D55 gate,
ML rollout ve canlı operasyon kabulü açık kalır. D51–D54 henüz commit/push/uzak CI görmedi.

## Tamamlanan kapsam

- [Model kartı](../nlp/model-card.md): kaynak revision, checkpoint/ONNX/tokenizer/
  manifest hash'leri, eğitim/dev seçimi, gerçek metriklerin kapsamı, başarısız
  kalibrasyon/quantization ve dağıtım/lisans sınırları.
- [Veri kartı](../nlp/dataset-card.md): güncel 1.3.0 üyelik kilidi, 437/94/94 split,
  provenance/dilim sayımları ve bağımsız kabul/PII taraması sınırları; önceki etiket
  incelemeleri korunur. D54 gold/sorgu/split üyeliği değiştirmez.
- [Monitoring](../nlp/monitoring.md): process-local, sabit yedi outcome ve yedi
  gecikme bucket'ı; thread-safe snapshot, sınırlı sıklıkta JSON emit ve startup
  başarısızlığı gözlemi. Sorgu/span/score veya kullanıcı etiketi tutulmaz.
- [Rollback runbook](../runbooks/nlp-rollback.md): canlı server-owned kapatma ve
  kalıcı `HEH_NLP_MODE=rules` başlangıcı; health/parse/resolve/worker doğrulaması.
  Artifact, DB ve kullanıcı verisi silinmez. API'de eğitim yoktur.

## Doğrulama

**315 backend unit testi PASS**, 14 yeni D54 testi. Eşzamanlı 1.000 kayıt sayımında
kayıp yok; bucket/snapshot sabit boyutta ve bağımsız kopyadır. NaN/Inf/negatif
duration, keyfi outcome ve tutarsız comparison reddedilir. 64 observation sınırında
tek aggregate emit ve aynı snapshot'ın gereksiz tekrar yazılmaması doğrulanır.
Başarısız startup hemen gözlemlenir; timeout/busy/başarı/disabled ayrılır.

Rules rollback'te bozuk/eksik bundle verilse bile worker constructor'ı çağrılmaz;
API M0 yanıtını döndürür. Serving source ağacındaki training framework import'larını
yasaklayan guard ve mevcut Torch-free subprocess testleri PASS. Kapatma bir yeni
shell process'inden canlı API flag'ini değiştirmiş gibi sunulmaz.

Ruff format/lint, strict Mypy, OpenAPI/TypeScript parity, split kaynak/üyelik ve
provider evidence kontrolleri PASS. Yeni/güncellenen kart ve runbook yerel linkleri
kontrol edildi. Frontend/native export, ML eğitimi ve PostgreSQL migration'ları
D54'te değişmediğinden tekrar çalıştırılmadı.

INFO log açıkken gerçek D50 FP32 ile localhost TCP HTTP: **625/625** başarılı
model karşılaştırması ve değişmeyen M0 intent; p95 **29,57ms**. 8 istemci/64 burst:
12 model karşılaştırması, 52 busy fallback, p95 **51,56ms**. Kapatma sonrası M0
isteği **5,92ms**. Aggregate sayaçlar: compared 637, busy 52, disabled 1; toplam
689 süre örneği. Timeout/error yok; worker process temizliği PASS.
[Hash ve snapshot JSON'u](w11-d54-observability.json).

Bu Windows CPU yerel ölçümü production kapasitesi, TLS/WAN veya Linux gecikmesi
değildir. Harici log toplayıcı/alarmlar kurulmadı; çalışma sırasındaki birikimli
mention sayımları drift veya doğruluk metriği sayılmaz. Model/veri kartının lisans
kayıtları dağıtım onayı yerine geçmez. Fiziksel cihaz/provider ve bağımsız NLP
kabulü `VERIFY_REQUIRED`; yayın kapısı `BLOCKED`. Sonraki iş D55 üretim gate'idir.
