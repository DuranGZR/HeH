# HeH. — Doğal Türkçe Ürün Arama Asistanı

**heh.**, kullanıcıların sesli veya yazılı doğal Türkçe ile tarif ettiği ürün kriterlerini yapısal kurallara ayıran, düzenlenebilir şekilde sunan ve açık kullanıcı onayıyla güvenli HTTPS Trendyol arama bağlantısı üreten minimalist mobil uygulamadır.

> **Bağımsızlık Beyanı:** HEH bağımsız bir arama bağlantısı oluşturucusudur; Trendyol'un resmî ürünü veya iştiraki değildir. Ürün kataloğu barındırmaz, web kazıma (scraping) yapmaz ve yalnızca izinli HTTPS `www.trendyol.com` bağlantıları açar.

## Geliştirme Durumu ve Yetkili Plan

[Ana plan — W1–W18 / D01–D90](HEH_MASTER_PLAN_V2_NLP.txt), kullanıcının 29.11.2026 talebiyle
yeniden yürürlüktedir. S00–S12 planı iptal edilmiştir; yalnız [tarihçe](docs/archive/HEH_MASTER_PLAN_V3_S_CANCELLED_2026-11-29.txt)
olarak saklanır. M1, DistilBERTurk fine-tuning, BERTurk referansı ve hibrit/ONNX deneyleri eski plandaki kapsamıyla korunur.
Yazılım kontrolleri, veri bütünlüğü ve ürün yayın onayı ayrı değerlendirilir. Gerçek cihaz STT,
mobil provider kanıtı ve bağımsız kritik kabul seti tamamlanmadan **ürün yayın kapısı BLOCKED** kalır.
M0, yerel geçmiş/ayarlar ve güvenlik yazılımı mevcut; gerçek cihaz sesi, mobil provider,
widget, geçmiş kalıcılığı ve canlı deploy/rollback doğrulamaları `VERIFY_REQUIRED` kalır.
Eski plandaki tarihli tamamlanma işaretleri güncel kabul kanıtı değildir; güncel ilerleme notu ana planın başındadır.

- Cinsiyet belirtilmeyen `mont`, erkek filtresine dönüştürülmez.
- Çözümlenemeyen koşullar görünür `unparsed` kriteriyle metinde korunur.
- Mevcut `prc` kanıtı tam lira ve dahil sınırlar içindir. `<`, `>` veya ondalıklı sınırlar
  yuvarlanıp kesin filtre diye gösterilmez; yaklaşık fiyat tercihi de kesin filtreye dönüşmez.
- Ayrı marka AND koşulları provider'ın OR parametresine çevrilmez; karma kategori belirsizliği açıklanır.
- API span konumları `normalized_query` içindeki Unicode codepoint konumlarıdır.
- Mapping kanıtları 7 günlük süreye ve SHA-256 kontrolüne bağlıdır; checksum dijital imza değildir.
- Android widget şu anda kapalıdır. Native doğrulama olmadan iki platform desteği tamamlandı denmez.
- W8 korpusu geliştirme verisidir; eski ve yeni sayılar bağımsız genel doğruluk kanıtı değildir.

[Güncel benchmark](docs/quality/nlp-w8-gate.md) · [Düzeltme ve doğrulama kaydı](docs/quality/semantic-safety-audit.md)

[29.11 genel uygulama denetimi](docs/quality/repository-audit-2026-11-29.md),
env/ignore/CI, veri güvenliği, arama-geçmiş akışı, bağımlılık ve gerçek paketleme
düzeltmelerini; test sonuçlarını ve kalan cihaz/yayın kabulünü ayrı raporlar.

W9 tamamlandı: [izole ML ortamı](ml/README.md) ve [ilk gerçek M1 eğitim deneyi](docs/quality/w9-m1-experiment.md)
mevcut. [D43 token/etiket hizalama](docs/quality/w9-d43-alignment.md) iki gerçek
tokenizer ile 625'er kayıtta geçti. M1 henüz API'ye açılmadı;
[D44–D45 GPU eğitimi ve karşılaştırması](docs/quality/nlp-w9-gate.md) tamamlandı.
İki transformer yalnız çevrimdışı araştırma adayıdır; API M0 kullanır.
[D46 kural kilitli aday grafiği](docs/quality/w10-d46-hybrid.md) gerçek checkpoint
ile 625 sorguda doğrulandı; yeni model mention'ları yalnız inceleme adayıdır.
[D47 semantik özellik eşleme deneyi](docs/quality/w10-d47-semantic.md) tamamlandı;
güvenli dev eşiği bulunamadığından otomatik semantik tamamlama kapalıdır.
[D48 kalibrasyon ve inceleme politikası](docs/quality/w10-d48-calibration.md)
ölçüldü; doğrulama kapısını geçemeyen kalibrasyon etkinleştirilmedi.
  [D49 ONNX ve ablation ölçümü](docs/quality/nlp-ablation.md) tamamlandı:
  FP32/FP16 parity PASS, INT8 FAIL.
  [W10 seçim kararı](docs/adr/0007-nlp-model-decision.md): ürün yolu M0,
  W11 serving/shadow adayı ONNX FP32; otomatik ML filtresi kapalı.
  [W10 hafta kapanışı ve kabul sınırları](docs/quality/nlp-w10-gate.md) kayıtlıdır.
[W14 geçmiş düzeltmeleri](docs/quality/w14-history-remediation.md): düzenlenmiş kriterleri
koruyan replay, 30 gün saklama süresi ve depolama hata bildirimi eklendi.

## Depo Yapısı

- `frontend/`: React Native (`0.88`) + Expo SDK `58` + strict TypeScript mobil istemci (`expo-widgets`, `expo-speech-recognition`)
- `backend/`: Python (`>=3.12`) + `uv` + FastAPI + Pydantic v2 API, M0 Türkçe deterministik CQU motoru (`infrastructure/nlp/rules`) ve PostgreSQL/Alembic katmanı
- `infrastructure/`: Yerel geliştirme için PostgreSQL 17 Docker Compose (`docker-compose.yml`)
- `ml/`: API'den izole eğitim/export/ölçüm kodu; ağırlıklar ve deney çıktıları Git dışıdır.
- `data/`: Versiyonlu geliştirme anotasyonları, üyelik manifestleri ve ML kavram kataloğu;
  ham kullanıcı/ses verisi `data/raw/` ve `data/audio/` altında Git dışında kalır.
- `docs/` ve `evidence/`: ADR, kalite raporu ve sürümlü provider kanıtları;
  özel kayıtlar yalnız `docs/private/` ve `evidence/private/` altında tutulur.
- `.github/`: Zorunlu CI (`ci.yml`) ve PR/Issue şablonları

## Modül Sınırları

- `frontend/` hiçbir iş mantığı, parser kuralı veya Trendyol URL parametresi üretmez; yalnızca `backend/` OpenAPI kontratını (`src/api/generated.ts`) tüketir.
- `backend/src/heh_api/domain/` hiçbir dış framework, FastAPI nesnesi veya ORM modeli import etmez.
- Çekirdek misafir arama hattı (`/api/v1/search/parse`, `/api/v1/search/resolve`, `/api/v1/search/capabilities`) PostgreSQL'e bağlı olmadan bellek-içi salt-okunur snapshot üzerinde çalışır (**Zero-DB Hot Path**). `/api/v1/health/ready` ayrı DB probe'u yapar; DB kesintisi misafir aramayı kapatmaz.

## Hızlı Kurulum ve Kalite Kapıları

Ön koşullar: `.node-version` ile sabitlenen Node.js `22.20.0`, `pnpm 12.x`, `uv`, Python `3.12+` (opsiyonel yerel DB için Docker Desktop).

### Ortam Değişkenleri

- Backend: `cp backend/.env.example backend/.env` (sırlar ve `.env` asla commit edilmez).
- Frontend: `cp frontend/.env.example frontend/.env` (`EXPO_PUBLIC_HEH_API_URL` mobil cihazın veya emülatörün erişeceği API adresini belirler).
- Staging: `cp infrastructure/.env.staging.example infrastructure/.env.staging`;
  yalnız örnekler Git'e girer. DSN içindeki kullanıcı/parola URL-encode edilmelidir.
- Staging overlay, Docker Compose 2.24+ ile ayrı `heh-staging` projesi/volume'u
  kullanır; yerel DB'ye bağlanmaz ve PostgreSQL host portu yayınlamaz. Eski volume
  silinmez/taşınmaz; yeni staging DB kendi migration'ını gerektirir.
- Release build açık bir HTTPS API adresi ister; mock arama ve mock ses release'de reddedilir.

### Yerel PostgreSQL 17 & Migration (Opsiyonel)

```powershell
$env:HEH_POSTGRES_PORT = "5433"
docker compose -f infrastructure/docker-compose.yml up -d --wait
cd backend
$env:HEH_DATABASE_URL = "postgresql+psycopg://heh:heh_local_dev@127.0.0.1:5433/heh"
uv run alembic upgrade head
```

Migration entegrasyon testi tabloları sıfırlar. Normal `heh`/staging DB'sinde
çalıştırılmaz; `HEH_TEST_DATABASE_URL` açıkça verilmiş `heh_test_*` DB zorunludur.
Örnek (PowerShell, depo kökünden; yalnız bu test için yeni DB):

```powershell
docker compose -f infrastructure/docker-compose.yml exec postgres createdb -U heh heh_test_local
cd backend
$env:HEH_TEST_DATABASE_URL = "postgresql+psycopg://heh:heh_local_dev@127.0.0.1:5433/heh_test_local"
uv run pytest -m integration -q
Remove-Item Env:HEH_TEST_DATABASE_URL
```

### Backend (`backend/`)

```bash
cd backend
uv sync --frozen --dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests scripts
uv run pytest -q
uv run python scripts/eval_m0_golden.py
uv run python scripts/generate_contracts.py --check
uv run python -m heh_api
```

Bu giriş `HEH_API_HOST`, `HEH_API_PORT` ve log seviyesini uygular; forwarded-IP
yetkisi yalnız `HEH_TRUSTED_PROXIES` ayarındadır. Hot reload için
`uv run uvicorn heh_api.main:app --reload --no-proxy-headers` kullanılabilir;
bu alternatifte host/port Uvicorn CLI argümanlarıyla verilir.

### API Örneği (`1-RTT POST /api/v1/search/parse`)

```json
POST /api/v1/search/parse
{"text": "3000 altı siyah M erkek mont", "locale": "tr-TR", "input_source": "text"}
```

OpenAPI/TypeScript şema senkronizasyonu: `cd backend && uv run python scripts/generate_contracts.py`

### Frontend & Native Development Build (`frontend/`)

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test:ci
npx expo config --type introspect
pnpm exec expo export --platform all --output-dir dist/check
```

`ios/` ve `android/` Expo config plugin'lerinden üretilen CNG çıktılarıdır;
asıl kaynaklar `app.config.ts` ve `widgets/` altında kalır. Build/cache/yerel
DB/model çıktıları Git dışında tutulur. Web sürücüsü native SQLite/WASM yüklemez.

React/React DOM/RSC `19.3.1` güvenlik yamasıyla sabittir. Expo'nun `19.3.0`
önerisine otomatik dönüşü önlemek için yalnız React ve React DOM sürüm kontrolü
hariç tutulur; React Native `0.88.1` peer aralığı `^19.3.0` ile uyumludur.
Diğer SDK paketleri `expo install --check` ile denetlenir. Fiziksel native kabul
bu yazılım uyumluluk kontrollerinden ayrıdır.

Widget (`expo-widgets`, iOS `group.com.heh.app`) ve sesli arama (`expo-speech-recognition`) izinleri `frontend/app.config.ts` üzerinde tanımlıdır; fiziksel cihaz testleri için `eas.json` `development` profiliyle `expo-dev-client` derlemesi gerekir.
