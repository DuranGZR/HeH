# S10 — Güvenlik, Gizlilik, İzin Envanteri ve Staging Operasyon Belgesi

- **Tarih:** 2026-11-29 (`S10`)
- **Kapsam:** Backend çalışma zamanı sertleştirme, HTTP güvenlik başlıkları, istek boyut/hız sınırlaması, gizlilik/izin envanteri, konteyner sertleştirmesi ve staging/prod ayrımı.
- **Durum Notu:** Kod ve otomatik birim/kontrat testleri tamamlanmıştır; canlı staging sunucusunda gerçek deploy ve geri alma tatbikatı (`live deploy + rollback drill`) hedef ortam sağlanana kadar `VERIFY_REQUIRED` kalır.

---

## 1. İstemci İzin ve Sensör Envanteri (`frontend/app.config.ts`)

| İzin / Yetenek | Platform | Durum | Kullanım Kuralı |
| :--- | :--- | :--- | :--- |
| Mikrofon / Konuşma Tanıma (`expo-speech-recognition`) | iOS (`NSSpeechRecognitionUsageDescription`, `NSMicrophoneUsageDescription`) & Android (`RECORD_AUDIO`) | Aktif (Kullanıcı tetiklemeli) | Yalnızca kullanıcı açıkça mikrofon düğmesine dokunduğunda açılır; ham ses kaydı sunucuya yüklenmez. |
| Ağ Erişimi (`INTERNET`) | iOS & Android | Aktif | Yalnızca HEH API (`/api/v1/search/*`, `/api/v1/health/*`) ve açık kullanıcı onayıyla HTTPS `www.trendyol.com` araması için kullanılır. |
| Yerel Veritabanı (`expo-sqlite`) / Web `localStorage` | iOS, Android, Web | Aktif (`Opt-out` destekli) | Arama geçmişi ve tercihler (`tema`, `varsayılan giriş`, `saklama sınırı 20/50/100`) yalnız cihazda tutulur; Trendyol URL'si geçmişte zorunlu tutulmaz, istenirse tekil/toplu silinebilir veya kayıt kapatılabilir. |
| App Group (`group.com.heh.app`) & Widget | iOS (`expo-widgets`) | Aktif (`iOS`), Kapalı (`Android`) | Yalnız `heh://search?mode=voice|text` derin linkini paylaşır; kullanıcı verisi veya sorgu metni taşımaz. Android widget native doğrulama olmadan kapalıdır (`ADR-0002`). |
| Konum, Kişiler, Kamera, Fotoğraflar, Reklam Kimliği (IDFA/AAID) | iOS & Android | **YOK / İSTENMEZ** | Uygulama kişisel kimlik, konum veya reklam takibi istemez. |

---

## 2. Veri Sınıflandırma ve Sorgusuz Log Politikası

- **Misafir Arama Çekirdeği (`Zero-DB`):** `/api/v1/search/parse`, `/api/v1/search/resolve`, `/api/v1/search/capabilities`, `/api/v1/health/live`, `/api/v1/health/ready` uçları veritabanına kullanıcı sorgusu yazmaz.
- **Yapısal Log Redaksiyonu (`heh_api.core.logging.JsonRedactingFormatter`):**
  - Yalnız izinli meta anahtarlar (`event`, `method`, `path`, `status_code`, `duration_ms`, `error_type`, `request_id`) loglanır.
  - `text`, `query`, `raw_query`, `normalized_query`, `transcript`, `password`, `secret`, `token`, `authorization`, PostgreSQL DSN dizgeleri ve Trendyol `sr?q=...` değerleri otomatik `[REDACTED]` ile maskelenir.
- **`422` Hata Ayıklama ve Bilgi Sızıntısı Koruması:**
  - `SearchParseRequest` ve `SearchResolveRequest` modellerinde `hide_input_in_errors=True` etkindir.
  - `RequestValidationError` işleyicisi malformed JSON içeriklerini (`json_invalid`) ve ham sorgu alanlarını hata gövdesine yansıtmaz (`text` / `raw_query` / `normalized_query`).

---

## 3. API Çalışma Zamanı Sertleştirme Kontrolleri

| Kontrol | Varsayılan (`env != test`) | Sorumlu Modül |
| :--- | :--- | :--- |
| İstek Gövde Limiti | `HEH_MAX_REQUEST_BYTES=65536` (hem `Content-Length` hem streaming chunk denetimi) -> `413 PAYLOAD_TOO_LARGE` (`ApiErrorResponse`) | `RequestSizeLimitMiddleware` |
| İstek Hız Sınırlaması | `HEH_RATE_LIMIT_ENABLED=true`, `120 istek / 60 sn` (IP başına kayan pencere; `/api/v1/health/live` ve `OPTIONS` muaf) -> `429 RATE_LIMIT_EXCEEDED` + `Retry-After` | `RateLimitMiddleware`, `SlidingWindowRateLimiter` |
| Güvenilir Proxy Çözümleme | `HEH_TRUSTED_PROXIES=[]` — Güvenilmeyen istemcilerin sahte `X-Forwarded-For` başlıkları yoksayılır; yapılandırılırsa sağdan sola ilk güvenilmeyen hop alınır | `resolve_client_ip`, `Settings` |
| Güvenlik Başlıkları | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store`; `staging/production`'da ek `Strict-Transport-Security` | `SecurityHeadersMiddleware` |
| Docs & CORS Fail-Closed | `staging/production` ortamlarında `/docs` ve `/redoc` kapalıdır (`None`); `cors_allowed_origins` boş varsayılandır (`[]`) ve doluysa yalnızca `https://` kabul eder (`*` yasaktır) | `Settings`, `main.py` |
| Konteyner Sertleştirmesi | Non-root kullanıcı (`heh`, UID `10001`), `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `--no-server-header`, yerleşik HTTP `HEALTHCHECK` | `backend/Dockerfile`, `infrastructure/docker-compose.staging.yml` |

---

## 4. Ortam Ayrımı, Yedekleme ve Staging Deploy / Geri Alma Tatbikatı

### Ortam Ayrım Matrisi
1. **Local Development (`HEH_ENV=development`):** Yalnız `127.0.0.1`; Expo web localhost CORS'a açık; `/docs` etkin; yerel Postgres opsiyonel (`infrastructure/docker-compose.yml`).
2. **Offline CI / Unit Test (`HEH_ENV=test`):** Giden ağ bağlantısı socket seviyesinde kilitli (`conftest.py`); rate limiter varsayılan olarak kapalı (`HEH_RATE_LIMIT_ENABLED` açıkça verilmedikçe).
3. **Staging (`HEH_ENV=staging`) & Production (`HEH_ENV=production`):** HTTPS reverse proxy (Nginx/Caddy/ALB) arkasında TLS sonlandırma; `HEH_TRUSTED_PROXIES` yalnız proxy CIDR'ına kilitli; `.env.staging` / sır yöneticisi dışarıda; CORS varsayılan kapalı veya yalnız `https://` originleri.

### Yedekleme, Geri Yükleme ve Geri Alma Prosedürü (`Runbook`)
- **Staging Yığına Çıkış Doğrulaması:**
  1. `docker compose -f infrastructure/docker-compose.yml -f infrastructure/docker-compose.staging.yml config -q`
  2. API ayağa kalktıktan sonra `GET /api/v1/health/live` (`200`) ve `GET /api/v1/health/ready` (`200`, `mapping_snapshot="ready"`) doğrulaması.
- **PostgreSQL Yedekleme & Geri Yükleme (Hesap/Denetim Modülü Etkinleştiğinde):**
  - Yedek alma: `pg_dump --format=custom --no-owner --no-acl -h 127.0.0.1 -U "$HEH_POSTGRES_USER" "$HEH_POSTGRES_DB" > backup_$(date -u +%Y%m%dT%H%M%SZ).dump`
  - Geri yükleme: boş kurtarma veritabanında `pg_restore --clean --if-exists --no-owner -d "$TARGET_DB" backup_....dump` + `uv run alembic current`.
- **Uygulama Sürüm Geri Alma (`Rollback`):**
  1. Önceki imaj etiketini (`ghcr.io/.../heh-api:<previous-sha>`) ayağa kaldırıp `/api/v1/health/ready` kontrolünü doğrula.
  2. Şema sürümü geri alınacaksa yalnızca test edilmiş `uv run alembic downgrade -1` uygula (veri düşüren geri almalar yedek sonrası çalıştırılır).
  - *Durum:* Canlı hedef sunucu henüz bağlanmadığı için gerçek staging deploy/rollback tatbikatı `VERIFY_REQUIRED` olarak işaretlidir.
