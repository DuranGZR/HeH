# W11 / D53 — Sınırlı ONNX shadow ve M0 fallback

Tarih: 30.11.2026. **Yerel yazılım ve yerel HTTP gecikme kabulü PASS.**
Ürün kriterlerini M0 üretir; modelin filtre yetkisi veya ML rollout onayı yoktur.
W11 haftalık gate, bağımsız NLP ve fiziksel kabul ayrı kalır.

## Çalışma ve kapatma

Varsayılan `HEH_NLP_MODE=rules` modeli yüklemez ve worker oluşturmaz. Opt-in
`shadow` için `HEH_NLP_MODEL_BUNDLE` mutlak bir dizin olmalıdır. Registry yalnız
D50 FP32 manifest/model/tokenizer hash'lerini kabul eder. Docker kullanılırsa
dizin container içindeki belirtilen yola ayrıca read-only mount edilir; staging
Compose bu env'i geçirir, otomatik model volume'u veya indirmesi yapmaz.
`hybrid` mode hâlâ startup'ta reddedilir.

Uygulama lifespan startup'ında tek ayrı Python/CPU worker başlar; hash/session
yüklemesi ve `mont` warmup'ı request yolundan önce yapılır. Başlangıç en çok
10 saniye bekler; eksik/bozuk bundle veya başarısız startup M0'a düşer. Rules-only
başlangıcında bu bekleme ve model maliyeti yoktur. Worker başına model RAM'i vardır;
çoklu Uvicorn process'i açmak model kopyalarını da çoğaltır.

Her request önce M0 sonucunu hesaplar. Worker boşsa aynı sorgu geçici yerel IPC
ile karşılaştırılır; worker stdout'u sadece sürüm ve sınırlı aday/inceleme/kuralca
kapsanan adetleri taşır. Veri dosyasına, query hash'ine veya kullanıcı/ses kaydına
yazılmaz. İnceleme adayları ve skorları API kriterlerine eklenmez.

Worker'a tek istek kabul edilir; meşgulken yeni sorgu kuyruklanmaz ve request M0
ile devam eder. IPC gönderme/bekleme/doğrulama için sabit **120ms** bütçe vardır.
Timeout, bozuk yanıt veya hata worker'ı kill eder; bekleyen işin arka planda
bitmesi beklenmez. Reaping/pipe kapatma ayrı cleanup thread'inde yapılır. Aynı
worker yeniden başlatılmaz; sürekli cold-start ve biriken inference işi oluşmaz.
Bir request'in toplam süresi M0, serialization ve scheduler maliyetlerini de içerir;
120ms tüm HTTP isteği için hard realtime garantisi değildir.

`app.state.nlp_flags.disable()` canlı server-owned kill switch'tir; devam eden
worker'ı kapatır ve yeni model çağrılarını engeller. Yönetim endpoint'i eklenmedi.
Kalıcı kapatma `HEH_NLP_MODE=rules` ile kontrollü restart'tır. Parse ve health modu
canlı flag'den okunur; timeout olan **aynı yanıt** da `rules`, model sürümü null
döndürür. Başarılı karşılaştırmada `shadow` ve gerçekleşen model sürümü bildirilir;
çıkan intent ve provider çözümü M0'dır. `/resolve` shadow çalıştırmaz.

## PII'sız ölçüm

`nlp_shadow_result` log'u yalnız enum outcome, duration ve sınırlandırılmış adetleri
taşır. Sorgu, span, skor, telefon/e-posta, dosya yolu veya native exception mesajı
loglanmaz. Worker stderr'i dev/null'a gider; hatalar güvenli enum'a çevrilir.
Sorgular IPC belleğinde request süresince işlenir; bu, PII'yi modelin hiç görmediği
anlamına gelmez. Karşılaştırma kalıcı kullanıcı verisi üretmez. Genel aggregate
monitoring/model card/rollback işleri D54 kapsamındadır.

## Kabul kanıtı

- **301 backend unit testi PASS**, D53 kapsamında 15 yeni test. Ruff format/lint,
  strict Mypy ve OpenAPI/TypeScript parity PASS. Mevcut Starlette/httpx deprecation
  uyarısı test hatası değildir; 4 PostgreSQL integration testi seçilmedi.
- D53 testleri gerçek küçük subprocess'lerle 120ms timeout/kill, busy fallback,
  crash/bozuk yanıt, allowlist model kimliği, canlı kill switch, eksik artifact,
  config doğrulaması, PII'sız log, M0 eşliği ve timeout yanıt modunu kapsar.
- Test sırasında uyuyan worker 10 saniyeyi tamamlamadan öldürüldü; timeout HTTP
  isteği 350ms sınırının altında M0 döndü. Test süresi sınırı yükseltilmedi.
- Gerçek D50 FP32 ile loopback TCP HTTP üzerinde 625 geliştirme sorgusunda tüm
  model karşılaştırmaları ve M0 intent eşliği PASS. Sequential ve 8 istemcili
  burst p95, startup ve canlı kapatma ölçümleri [hash'li JSON'dadır](w11-d53-shadow.json).
  Her iki ölçülen p95 **350ms altında**. Burst'te meşgul istekler M0'a döndü;
  bu, her eşzamanlı isteğin ONNX çalıştırdığı anlamına gelmez.
  Son koşum: sequential **29,18ms p95**, burst **55,31ms p95**; burst'te 13 model
  karşılaştırması ve 51 busy fallback. Canlı kapatma sonrası istek **5,56ms**.
- Uygulama kapanınca worker process'i temizlendi; görev sonunda kalan shadow
  Python process'i olmadığı ayrıca kontrol edildi. API'de Torch/Transformers yüklenmedi.
- OpenAPI/TS parity, config/Compose, veri üyeliği/kaynak ve provider evidence
  kontrolleri PASS. Veri/gold etiketleri değiştirilmedi.

## Sınırlar

Bu ölçüm Windows amd64 CPU ve yerel TCP bağlantısıdır; WAN/TLS, Linux serving
gecikmesi, uzun süreli production yükü veya bağımsız NLP kalite artışı değildir.
Frontend/native paketleri, ML eğitimi ve PostgreSQL migration'ları D53'te
değişmediğinden tekrar çalıştırılmadı. D51–D53 henüz push/uzak CI görmedi.
Fiziksel iOS/Android/provider kabulü `VERIFY_REQUIRED`; yayın kapısı `BLOCKED`.
