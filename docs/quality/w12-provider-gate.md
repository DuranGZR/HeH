# W12 / D56–D60 — Provider Gate

30.11.2026. **Yazılım/web kapsamı TAMAMLANDI.** D59 fiziksel uygulama kabulü
`VERIFY_REQUIRED`; tam Provider Gate ve yayın `BLOCKED`. Kullanıcının kararıyla
gerçek telefon testleri tüm kodlama tamamlandıktan sonra yapılacak.

| Gün | Sonuç | Kanıt |
| --- | --- | --- |
| D56 | TAMAMLANDI: beş kategori, hash/ref/tarih, yedi günlük expiry, disabled/future/stale fallback, Zero-DB paket | [Web kanıtı](provider-evidence-v2.md), [kaynak](../../evidence/W12/README.md) |
| D57 | TAMAMLANDI: altı gözlenmiş exact SEO route, canonical OR, AND/NOT koruması, uzun kuyruk q+prc | [Web senaryoları](provider-evidence-v2.md) |
| D58 | TAMAMLANDI: backend/istemci 37 ortak URL sınır örneği, 120 örnekli encoding property testi, HTTPS fallback | [Ortak corpus](../contracts/provider-url-cases.v1.json) |
| D59 | WEB TAMAMLANDI: 17 canlı senaryo, her vitrin kategori için üç senaryo; APP/MOBILE VERIFY_REQUIRED | [Seçili DOM kontrolleri](../../evidence/W12/browser-observations.json) |
| D60 | YAZILIM/WEB TAMAMLANDI: applied/query-only/unsupported ayrımı, dürüst CTA ve görünür provider sınır notu | [Kapsam](filter-coverage.md), [ADR-0008](../adr/0008-provider-claims.md) |

## Tekrarlanabilir yazılım ve veri kontrolleri

- Backend: Ruff format/lint, Linux/Windows Mypy, **390 test PASS**; dört PostgreSQL
  entegrasyon testi yerelde bu koşuma dahil değildir, yalnız CI'nin silinebilir DB'sinde çalışır.
- Frontend: format/lint/TypeScript, **24 paket / 153 test PASS**. Expo introspect
  ve iOS/Android/web production export PASS; export cihaz kurulumu/kabulü değildir.
- OpenAPI/TypeScript ve mapping schema parity, eski W1 matrisi ve yeni
  `uv run python -m scripts.verify_provider_gate` PASS. CI bu gate'i çevrimdışı çalıştırır.
- Beş kategori ve 17 web kaydı; kök ve paket kanıt SHA256 aynı. Önceki W1 kaydı
  korunur; NLP geliştirme/split/gold etiketleri değiştirilmedi.
- [625 sorguluk kapsam raporu](w12-provider-gate.json): 2.763 kriterden 594'ü
  web parametresine bağlandı, 1.751'i metin, 418'i unsupported. Her kriter tek
  bucket'ta ve intent değişmeden korundu. Bu ölçüm bağımsız NLP doğruluğu değildir.
- Linux/amd64 Docker build ve ağsız/read-only/UID 10001 HTTP smoke; paket içindeki
  kanıtla DB ve repo evidence klasörü olmadan açılır. Varsayılan API M0/rules,
  `onnx_model_version=null`; ML üretime açılmadı.

Web gözlemleri 30 Kasım tarihlidir; kanıtların en erken süresi 7 Aralık 2026'da
dolar. Tarih ilerleyince runtime otomatik UNKNOWN/query-only olur; bu rapor
otomatik güncel kanıt sayılmaz ve gözlem yapmadan expiry uzatılmaz.

## Açık kabul ve devam noktası

Gerçek iOS/Android seçili filtre, universal link/geri dönüş ve provider app
görünümü doğrulanmadı. Bağımsız NLP/ASR kabulü ve canlı deploy/rollback önceki
haftalardan açık kalır. Kullanıcının telefon ertelemesi yayın onayı değildir.
Bu hafta yeni eğitim yapılmadı; model/etiket kararı W11'deki RULES_ONLY olarak kalır.

[Hafta sonu PR #28 ve CI kontrolleri](https://github.com/DuranGZR/HeH/pull/28/checks).
Uzak check sonucu GitHub kaydından okunur. Bir sonraki plan adımı
**W13 / D61 widget routing contract**; W12
görevinin parçası olarak başlatılmadı. Canlı deploy/yayın yapılmadı.
