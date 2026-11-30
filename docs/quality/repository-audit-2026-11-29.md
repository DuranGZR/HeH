# Genel uygulama denetimi ve düzeltmeler — 29.11.2026

Başlangıç: 29.11.2026. Son kontrol ve tamamlanma: 30.11.2026.

30.11 uzak CI takip notu: aşağıdaki ilk yerel denetimin ardından kullanıcı
onayıyla [PR #26](https://github.com/DuranGZR/HeH/pull/26) birleşti (`9ff2709`).
PR [46349950190](https://github.com/DuranGZR/HeH/actions/runs/46349950190) ve main
[46350271521](https://github.com/DuranGZR/HeH/actions/runs/46350271521) koşumlarında
Backend, PostgreSQL, Frontend, Offline ML ve CI Gate PASS. Bu sonuçlar sonraki
D51 çalışma ağacı değişikliklerinin uzak CI kabulü değildir.

HEH, Türkçe sorguyu düzenlenebilir kriterlere ve güvenli provider bağlantısına
çeviren mobil/web istemci, Zero-DB API ve ayrı çevrimdışı ML ortamından oluşur.
Bu denetimde varsayılan tek Uvicorn süreci, misafir arama yolu ve cihaz başına
en fazla 100 / 30 günlük yerel geçmiş esas alındı. Bu bir yeni W/D aşaması veya
yayın onayı değildir; W11/D51 geliştirmesi ayrı durur.

Backend girişleri/config/middleware, parse/resolve ve URL güvenliği, mapping
kanıtları, PostgreSQL/migration, frontend arama/kriter/replay/yerel depo/ses
yaşam döngüsü, ML yükleme/export/parity, bağımlılıklar, Docker/CI/env/ignore ve
güncel dokümanlar risk odaklı incelendi. Her arşiv satırı ve her olası sorgu elle
incelenmiş değildir; eski raporlar güncel tamamlanma kanıtına dönüştürülmedi.

## Doğrulanan ve düzeltilen bulgular

P1 yanlış sonuç/veri kaybı/güvenlik veya bozuk build; P2 güvenilirlik ve yapılandırma
hatasıdır. Aşağıdaki 20 grup, ilişkili küçük düzeltmeleri birlikte toplar.

| No | Öncelik | Sorun ve etkisi | Yapılan düzeltme / kanıt |
| --- | --- | --- | --- |
| 1 | P1 | Migration testi normal DB üzerinde `downgrade base` çalıştırabilirdi. Ayrıca yerel/staging Compose aynı proje, container ve volume adını kullanıyor; staging yerel datayı devralabiliyordu. | Açık `HEH_TEST_DATABASE_URL` ve `heh_test_*` adı zorunlu; 4 test yalnız geçici DB'de çalıştı. Staging ayrı `heh-staging` proje/volume/container kullanır ve host DB portu yayınlamaz; eski veri silinmez/taşınmaz. Config çıktısıyla ayrılık doğrulanır. |
| 2 | P1 | Bağımlılık taraması RSC için kritik, glob/minimatch ve Python test/ML paketleri için ek duyurular buldu. | React/React DOM/RSC 19.3.1, glob 14.0.2, minimatch 11.0.1, pytest 9.2.0, ONNX 1.22.0, Transformers 5.24.1 kilitlendi. Son üç ortam taraması: 0 bilinen bulgu. |
| 3 | P1 | Arama ekranının menüsünden geçmiş açılınca sahte route anahtarı eski `q` parametresiyle uyuşmuyordu; düzenlenen 1500–2500 fiyatı yeniden parse edilip 0–3000 oluyordu. | Home ile aynı `replayId` navigasyonu; tek replay akışı. React Query mutation nesnesi yerine kararlı `mutateAsync` callback'i kullanılır. Tam ekran testi önce FAIL, düzeltmeden sonra PASS; gerçek tarayıcı/API replay'i fiyatı korudu ve parse sayısı 1 kaldı. |
| 4 | P1 | Fiyat editöründe değerleri değiştirmeden Uygula'ya basmak, hariç sınırı dahil ve tercihi zorunlu filtreye çevirebiliyordu. | Sayısal sınırlar aynıysa özgün intent korunur; inclusivity/modality değişmez. Gerçek değişiklikte dahil alt/üst sınır etiketleri “En az/En fazla” olur. Regresyon testi var. |
| 5 | P1 | Production web export, kullanılmayan native SQLite import'undan WASM worker'ını çözmeye çalışıp başarısız oluyordu. Ayrıca hareketli ambient SVG mobil viewport dışına taşıp yatay scroll oluşturuyordu. | `sqliteDriver.web.ts` web yolunu ayırır; ortak tipler `sqliteTypes.ts` içindedir. Yalnız dekoratif ambient katmanı kırpılır; içerik gizlenmez. Native SQLite/WASM web'e taşınmaz. Üç platform export ve dar ekran kontrolü ile doğrulanır. |
| 6 | P1 | Eşzamanlı tema/geçmiş ayarı değişiklikleri aynı eski snapshot'ı okuyup birbirini siliyordu. | Web mutasyonları senkron cache adımı kullanır; SQLite mutasyonları sıraya alınır. Birlikte gelen iki ayar ve save→clear regresyonları PASS. |
| 7 | P2 | SQLite ayarları birden çok SQL yazmasıyla kısmen kalabilirdi; ikinci yazma hatası ilkini geri almıyordu. | Kuyruktaki her mutasyon transaction içindedir; hata ROLLBACK yapar, hata sonraki kuyruğu zehirlemez. Gerçek Node SQLite motorunda ilk yazmadan sonraki disk hatası enjekte edilip önceki ayarların korunduğu doğrulandı. |
| 8 | P2 | Eski uygulama daha yeni SQLite şemasını tanımadan değiştirmeyi deneyebilirdi. | Desteklenenden yeni `user_version` reddedilir; DB'ye yazılmaz ve cihaz deposu güvenli geçici oturuma düşebilir. Regresyon testi var. |
| 9 | P2 | Depo hazır olmadan işlem ikinci bir depo açabiliyor, başarısız initialization/unmount bağlantıyı kapatmayabiliyordu. | Tek initialization promise'i beklenir. Provider kendi açtığı depoyu kapatır, enjekte edilmiş depoyu sahibine bırakır; PRAGMA hatasında native handle kapanır. Hazır olmadan ayar değiştirme testi PASS. |
| 10 | P2 | Web geçmişi truthy fakat bozuk `intent` değerlerini geçerli kayıt sayıyordu. | Web ve SQLite ortak snapshot şekil kontrolü kullanır; bozuk kriter/group yapıları replay'den önce elenir. Yerel JSON, backend gold etiketi veya parser doğruluğu sayılmaz. |
| 11 | P2 | API adresinin yalnız `http` öneki kontrol ediliyor; release loopback/HTTP/mock ayarıyla sessizce devam edebiliyordu. | Geçerli hostname/protocol, credentials/query/fragment ve timeout kontrolü; release'de açık HTTPS adresi gerekir, mock arama/ses reddedilir. Release yapılandırma testleri PASS. |
| 12 | P2 | Belgelenmiş `HEH_API_HOST/PORT`, sabit Uvicorn komutuna aktarılmıyordu. | `python -m heh_api` doğrulanmış ayarlarla başlar; Docker aynı girişi kullanır. Healthcheck portu env'den alır. Forwarded-IP yetkisi tek başına uygulamanın proxy politikasındadır. Konteyner 8765'te gerçekten test edildi. |
| 13 | P2 | CORS listesi path/credentials içeren URL'leri origin sanabiliyor, uygulanmamış feature flag'leri sessizce true olabiliyordu. | Origin şekli startup'ta doğrulanır; rezerv ML reranker/account-sync/telemetry true ise açık hata verilir. Mevcut `rules` varsayılanı korunur. Testler PASS. |
| 14 | P2 | `infrastructure/.env.staging.example`, `.env.*` kuralına takılıp depoya hiç girmemişti. | `!.env.*.example` istisnası; gerçek `.env` dosyaları hâlâ ignore edilir. Placeholder örnek artık versiyonlanabilir. Git kurallarını gerçek Git ile test eden kontrol var. |
| 15 | P2 | Yerel SQLite journal'ları, model array/pickle'ları ve native build çıktıları yanlışlıkla eklenebilirdi; export sonrası Prettier üretilen JS'i denetleyip düşüyordu. | `.gitignore`, backend `.dockerignore` ve frontend `.prettierignore` kapsamı tamamlandı. CNG `ios/android` çıktıları, build/cache, ham veri ve ağırlıklar kaynakla karışmaz. Asıl widget/config kodu korunur. |
| 16 | P2 | Web `window.open(..., noopener)` başarılı açılışta da null döner; kod bunu hata sayıp ikinci sekme açmaya çalışıyordu. | Null hata sayılmaz; varsayılan web yolu gereksiz async capability probe'u beklemez. Unit ve tarayıcıda tek açılış çağrısı doğrulandı. Popup engelleyicinin sonucu güvenilir biçimde tespit edilemez. |
| 17 | P2 | `1..000,50` / `12.34,56` gibi bozuk Türkçe fiyat taslakları noktalar silinerek geçerli paraya dönüştürülüyordu. | Virgüllü fiyatlarda binlik/ondalık biçimi doğrulanır; hatalı biçim reddedilir, `1.000,50` korunur. Test var. |
| 18 | P2 | SDK paketleri önerilen uyumlu sürümlerden gerideydi; splash config plugin'i ve Node alt sürüm sınırı eksikti. | SDK 58 uyumlu paketler güncellendi, splash plugin'i eklendi, Node aralığı RN ile hizalandı. React güvenlik yamasının geri alınmaması için yalnız React/React DOM Expo version check dışında; native peer aralığı ve gerçek paketleme ayrıca kontrol edildi. |
| 19 | P2 | CI emekli Node 20 action pin'leri kullanıyor ve başarılı unit testleri bozuk Metro export'unu yakalamıyordu. | Resmî tag'lerden doğrulanan SHA'larla Node 24 action sürümleri sabitlendi; üç platform export ve Expo introspection gate'i eklendi. `actionlint` PASS; bu değişikliklerin uzak CI koşumu henüz yapılmadı. |
| 20 | P2 | Güvenli parolanın `%40` gibi URL kodları Alembic test config'inin ConfigParser interpolation'ını bozuyordu; README normal DB'de destructive test örneği veriyordu. | Config'e yazarken `%` kaçırılır, okunan DSN korunur. Test ve PowerShell kurulum belgeleri ayrı silinebilir DB'ye göre güncellendi; Alembic path separator açıkça tanımlandı. |

## Doğrulama

- Backend: Ruff format/lint, mypy, **251 unit test PASS**; OpenAPI/TypeScript/mapping
  sözleşme eşliği, kaynak hash/437–94–94 üyelik/sızıntı ve provider kanıt kontrolleri PASS.
- PostgreSQL 17: yalnız bu işe ait tmpfs konteynerde **4 integration test PASS**.
  Normal geliştirme/staging DB'si veya kalıcı kullanıcı verisi kullanılmadı.
- Frontend son tam koşum: **23 suite / 111 test PASS**, Prettier/ESLint/TypeScript PASS.
  Ağır işleri paralel çalıştırırken iki test 5 saniyelik yerel süre sınırına takıldı;
  süre eşiği yükseltilmedi, final koşum ağır işler bittikten sonra `--runInBand` ile yapıldı.
- ML: kilitli güncel ortam, Ruff format/lint ve **53 test PASS**. Küçük modellerle
  gerçek optimizer/checkpoint/ONNX export/dinamik şekil/Unicode subprocess testleri ağsızdır.
- Gerçek kayıtlı Distil checkpoint'i yeni Transformers ile 625 ham ve 625 normalize
  girdide önceki span/kategori/OOD kararlarını **%100** korudu.
  [Parity JSON](repository-audit-model-parity.json). Bu adımda tam GPU eğitimi tekrarlanmadı.
- `pnpm audit` (dev dahil), backend ve ML `pip-audit`: **0 bilinen bulgu**.
  Scanner verisi tarihe bağlıdır; sonuçlar [özet JSON'da](repository-audit-2026-11-29.json)
  hash ile kayıtlıdır. Peer dependency kontrolü ve frozen kurulumlar PASS.
- `expo install --check`, config introspection, web/iOS/Android Metro/Hermes export,
  yerel/staging Compose şeması, Docker build ve `actionlint` PASS.
- Sertleştirilmiş yerel Docker API: UID 10001, salt okunur dosya sistemi,
  Torch/Transformers ve `/app/.env` yok; env portu 8765. DB kapalıyken parse 200,
  readiness `status=ok, db_status=degraded` kaldı.
- Chrome'da production web paketi + gerçek yerel API ile metin arama, kriter
  kaldır/geri al, fiyat düzenleme ve geçmiş replay denenmiştir. API'nin sentetik
  HTTPS adresi Playwright üzerinden yerel HTTP API'ye köprülendi; gerçek TLS
  veya canlı provider kabulü değildir. Dış açılış sahte `window.open` ile sayıldı;
  Trendyol'a ağ isteği veya kullanıcıya ait arama gönderilmedi.
- Ambient katmanı maksimum 1,055 ölçeğe zorlanarak 360/390/1280 px genişliklerde
  yatay taşma olmadığı doğrulandı. Test tarayıcıları ve süreç ağaçları kapatıldı;
  bu işe ait üç geçici konteyner durdurulup kaldırıldı.
- Gerçek `.env` içerikleri rapora alınmadı ve değiştirilmedi. Bilinen `.env`
  yollarının Git geçmişinde kayıtlı olduğu görülmedi. Takipli kaynaklarda secret
  taramasının adayları hash'ler, test örnekleri ve yerel/ephemeral placeholder'lardı;
  gerçek sır tespit edilmedi. Bu bir tam Git geçmişi gizlilik sertifikası değildir.

## Yerleşim ve sınırlar

`backend/src` ürün API'si, `backend/scripts` çevrimdışı veri/audit CLI'ları,
`ml/` ayrı araştırma ortamıdır. `data/ontology` ML kavram açıklamaları, paket
içindeki backend ontology ise çalışan parser sözlüğüdür; aynı sorumluluk
olmadıkları için birleştirilmedi. Paylaşılan SQLite tipleri platform sürücüsünden
ayrıldı. Arşiv/rapor dosyaları sırf adında eski S numarası var diye taşınmadı;
aktif iş sırası yalnız ana plandaki W/D'dir.

Ana 625 kayıt, gold etiketleri ve split üyeliği değiştirilmedi. W9/D49 raporları
eski paketleriyle tarihsel ölçüm olarak korunur; yeni kütüphane sürümünün yeni
bağımsız kalite/kalibrasyon onayı olduğu iddia edilmez. API **M0** olarak kalır.

Fiziksel iOS/Android mikrofon, native SQLite kalıcılığı, widget, provider dönüşü,
gerçek ASR, bağımsız NLP kabulü ve canlı deploy/rollback/yük/pilot testleri
**VERIFY_REQUIRED**. Bu denetim, plandaki yapılmamış D51–D90 işlerini bitmiş saymaz.
Yayın kapısı **BLOCKED**. Commit/push/deploy bu denetimde yapılmadı.

Resmî davranış/güvenlik kaynakları:
[noopener dönüşü](https://developer.mozilla.org/en-US/docs/Web/API/Window/open#noopener),
[RSC duyurusu](https://github.com/advisories/GHSA-xqc2-xf4c-x3h3),
[minimatch duyurusu](https://github.com/advisories/GHSA-g3hv-75wg-m249),
[glob duyurusu](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4),
[Expo SDK 58](https://expo.dev/changelog/sdk-58).
