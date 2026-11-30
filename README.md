# heh. — Doğal Türkçe ürün araması

Sesli veya yazılı ürün tarifini düzenlenebilir kriterlere ayıran React Native / Expo uygulaması ve FastAPI backend. Kullanıcı onayıyla güvenli Trendyol arama bağlantısı açar. HEH bağımsızdır; Trendyol'un resmi ürünü değildir.

## Yapı

- `frontend/`: Expo SDK 58, React Native, TypeScript; ekranlar, cihaz depolaması, ses ve widget entegrasyonları.
- `backend/`: FastAPI, deterministik Türkçe NLP, provider URL doğrulaması, opsiyonel PostgreSQL/Alembic katmanı.
- `ml/`: API'den izole eğitim/export araçları. Model ağırlıkları ve araştırma verileri yayımlanmaz.
- `infrastructure/`: yerel/staging Compose ve TLS proxy yapılandırması.
- `tests/fixtures/`: istemci ve sunucunun paylaştığı küçük URL güvenlik regresyonları.
- `.github/`: kod kalite ve güvenlik kontrolleri; `.easignore`: mobil build yükleme sınırı.

Planlar, AGENTS.md, docs/, data/ ve evidence/ yereldir; Git'e girmez. Uygulamanın çalışması için gereken ontology/mapping kaynakları backend paketinde kalır. Gerçek .env, kullanıcı/ses kayıtları, dump, credential ve model ağırlıkları Git/build dışında tutulur.

## Kurulum

Node sürümü `frontend/.node-version`, pnpm sürümü `frontend/package.json` ile sabittir. Python 3.12+ ve uv gerekir.

Üç sır içermeyen örnek Git'tedir:

- [Backend ortam örneği](backend/.env.example)
- [Mobil ortam örneği](frontend/.env.example)
- [Staging ortam örneği](infrastructure/.env.staging.example)

Örneği aynı klasörde `.env` / `.env.staging` olarak kopyala; gerçek değerleri yerelde veya secret manager'da tut. Mobilde API adresi cihazın erişebildiği adres olmalıdır. Ürün/internal build HTTPS ister; mock arama/ses release'e giremez.

```text
cd backend
uv sync --frozen --dev --extra inference
uv run python -m heh_api
```

```text
cd frontend
pnpm install --frozen-lockfile
pnpm start
```

## Kalite

Backend içinden:

```text
uv run --extra inference ruff format --check .
uv run --extra inference ruff check .
uv run --extra inference mypy --platform linux src tests scripts
uv run --extra inference mypy --platform win32 src tests scripts
uv run --extra inference pytest -q
uv run python scripts/generate_contracts.py --check
uv run python -m scripts.check_repository
```

Frontend içinden `pnpm check`. ML içinden `uv run --extra training --extra export pytest -q`.

Varsayılan testler özel araştırma dosyalarını gerektirmez. `private_data` işaretli korpus/etiket/deney kontrolleri yalnız bu dosyaların yerelde bulunduğu ortamda `pytest -m private_data` ile ayrıca çalıştırılır; public CI bu kabulü geçmiş sayılmaz. PostgreSQL integration testleri açıkça ayrılmış silinebilir `heh_test_*` DB ve `HEH_TEST_DATABASE_URL` gerektirir; normal DB'de çalıştırılmaz.

## Davranış ve kabul sınırları

Misafir parse/resolve yolu DB ve hesaptan bağımsızdır. Varsayılan NLP M0 kurallarıdır; ONNX shadow opsiyoneldir, model aktif filtre üretmez. Fiyat/NOT/OR ve çözümlenemeyen koşullar korunur. Provider kanıtları süreli ve platforma bağlıdır; web kanıtı mobil filtre kabulü değildir.

Hesap sağlayıcısı/adaptör değişimi ertelendi; hesap özelliği kapalıdır. Sentry yalnız backend DSN'si açıkça verilirse sınırlı, temizlenmiş hata olayları gönderir; varsayılan kapalıdır. Kaynak/test başarıları gerçek cihaz, canlı sağlayıcı veya yayın onayı değildir.

İç dağıtım için frontend/eas.json `rc` profili ve frontend/.eas/workflows/internal.yml yalnız manuel tetiklenir. EAS CLI 27.11.0, gerçek preview API adresi ve platform signing bilgileri gerekir. Bu workflow mağazaya gönderim veya otomatik production rollout yapmaz.
