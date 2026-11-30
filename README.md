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
- Android widget yerel CNG/RemoteViews adaptörüyle kodlandı; iOS/Android fiziksel kabulü açık. Kaynak derlemesi cihaz signoff yerine geçmez.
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

### ONNX serving geliştirmesi (W11 / D51–D55)

API varsayılanı M0'dır. D51 registry yalnız ADR-0007'de seçilen FP32 manifest,
model ve tokenizer hash'leriyle yüklenir; ağırlıklar imaja/Git'e eklenmez.
Docker runtime inference bağımlılıklarını içerir; PyTorch/Transformers içermez.
Yerel serving testleri: `cd backend`, `uv sync --frozen --dev --extra inference`,
ardından `uv run --extra inference pytest -q`.

`ONNXQueryUnderstandingAdapter.analyze()` yalnız inceleme adayları ve değişmeyen
M0 grafiği döndürür; `parse()` ortak `QueryUnderstandingPort` sözleşmesini korur.
Eksik/bozuk artifact veya runtime hatası M0'a döner. Başarısız yükleme aynı
registry'de tekrar denenmez; yeniden denemek için yeni registry gerekir.
API parse yolu ortak `analyze()` sonucunu kullanır. `onnx_model_version` yalnız
başarılı model çalışmasında doludur; M0/fallback için null olur. Mevcut
`intent.criteria[].provenance` ve normalized_query span'ları korunur; inceleme
adayları kullanıcı kriterlerine eklenmez. `/resolve` NLP çalıştırmaz ve model
çalışması iddiası döndürmez. Eski istemciler için yeni model alanı opsiyoneldir.
Geçmiş replay'i yeni parse sayılmaz; yerel görünümde parser `not-run`, model null
olarak tutulur. Canlı düzenleme özgün parse kimliğini korur.

Varsayılan `HEH_NLP_MODE=rules` kalır. İnceleme için `HEH_NLP_MODE=shadow` ve
mutlak `HEH_NLP_MODEL_BUNDLE` yolu birlikte verilebilir. Docker'da bundle ayrıca
belirtilen container yoluna read-only mount edilmelidir; ağırlıklar indirilmez.
Worker startup'ta hash doğrulayıp ısınır. Her istekte ONNX en çok 120ms beklenir;
meşgul worker'a ikinci sorgu kuyruklanmaz. Timeout/hata worker'ı öldürür ve shadow'u
restart'a kadar kapatır. Canlı kill switch `app.state.nlp_flags.disable()`;
kalıcı kapatma `HEH_NLP_MODE=rules` ile yeniden başlatmadır. Hibrit rollout kapalıdır.
Ölçüm ve sınırlar: [D53 shadow kanıtı](docs/quality/nlp-shadow.md).
[D51](docs/quality/w11-d51-serving.md), [D52](docs/quality/w11-d52-provenance.md).

D54 sabit boyutlu thread-safe shadow sayaçları ve gecikme bucket'ları sağlar;
64 observation/60 saniye sonrasındaki ilk observation ve shutdown'da JSON snapshot
yazılır. Yeni metrics endpoint'i veya izleme servisi kurulmaz. Kullanım:
[monitoring](docs/nlp/monitoring.md), [model kartı](docs/nlp/model-card.md),
[veri kartı](docs/nlp/dataset-card.md), [M0 rollback](docs/runbooks/nlp-rollback.md).

D55 tekrarlanabilir gerçek ONNX/TCP harness'i:
`uv run --extra inference python -m scripts.nlp.serving_gate --bundle <mutlak-bundle-yolu> --output <yeni-json-yolu>`
(`backend/` içinden). [W11 sonucu](docs/quality/nlp-prod-readiness.md): ürün **RULES_ONLY**;
shadow opsiyoneldir, aktif hybrid/ML rollout onaylanmadı. Yazılım kapısı yayın onayı değildir.

Widget (`expo-widgets`, iOS `group.com.heh.app`) ve sesli arama (`expo-speech-recognition`) izinleri `frontend/app.config.ts` üzerinde tanımlıdır; fiziksel cihaz testleri için `eas.json` `development` profiliyle `expo-dev-client` derlemesi gerekir.

### Provider kanıtı ve URL güvenliği (W12)

Snapshot `2026.11.30.1` beş vitrin kategori için SHA256 ile bağlı paketlenmiş canlı
web gözlemlerini kullanır. DB veya startup network çağrısı yoktur. Kapalı, gelecekte
başlayan veya expiry geçmiş mapping uygulanmaz; kaynak hash/ID/platform uyuşmazlığı
startup'ta reddedilir. Yeni route yalnız tam gözlenmiş birleşimse SEO `-x-` kullanır;
diğer birleşimler canonical `/sr`, uzun kuyruk desteklenen fiyat + q yoluna döner.

`cd backend`, `uv run python -m scripts.verify_provider_gate` kaynak/paket eşliği ve
625 geliştirme sorgusunun kapsamını kontrol eder. CI bunu offline çalıştırır;
canlı gözlemler otomatik yenilenmez. 17 tarayıcı senaryosu mobil uygulama kabulü değildir.
[Web kanıtı](docs/quality/provider-evidence-v2.md), [kapsam](docs/quality/filter-coverage.md),
[iddia politikası](docs/adr/0008-provider-claims.md), [W12 kapısı](docs/quality/w12-provider-gate.md).

### Widget akışı (W13)

Küçük/orta iOS ve Android widget'ında Sesli Ara / Yazarak Ara hedefleri vardır.
Native giriş allowlist'ten geçer; tekrar dokunma eski taslak, mikrofon ve bekleyen
isteği iptal ederek boş aramayı açar. Mikrofon ayrıca kullanıcı dokunuşu gerektirir.
`pnpm check` widget mod zincirinin idempotence testini içerir. iOS ilk görünüm
compiler kontrolü `node scripts/verify-ios-widget-registry.cjs`; Android prebuild
sonrası gerçek SDK kontrolü `node scripts/verify-native-widgets.cjs` ile çalışır.

[Kontrat](docs/contracts/widget-links.md), [W13 kabulü ve açık cihaz testleri](docs/quality/w13-gate.md).
Expo Go yeterli değildir; extension/provider içeren development build gerekir.
