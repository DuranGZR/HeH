# HEH Risk Kaydı (`docs/risk-register.md`)

- **Son Güncelleme:** 2026-11-24 (W1 / D05 — Gate-0 Değerlendirmesi)
- **Puanlama:** `Olasılık (1..5) × Etki (1..5) = Skor (1..25)`
- **Eskalasyon Eşikleri:**
  - `>= 15 (CRITICAL / HIGH)`: Gündemin ilk maddesi; çözümsüzse yeni özellik eklenmez.
  - `9..14 (MEDIUM-HIGH)`: Aynı sprint içinde aksiyon planı gerekir.
  - `<= 8 (MEDIUM / LOW)`: Düzenli takip.

| ID | Risk | Puan (O×E=Skor) | Seviye | Güncel Durum & W1 (D01–D05) Bulguları | Önlem & Geri Alma Stratejisi |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **R-01** | Trendyol URL filtreleri değişiyor / mobil app davranışı ayrışıyor | `3 × 5 = 15` *(D02–D03 5 vitrin web kanıtı sonrası olasılık düşürüldü; mobil geçiş `VERIFY_REQUIRED`)* | **HIGH** | Web'de `prc=`, `wc=`, `wg=`, `wb=` (`%2C` OR), `wcl=`, `vr=` (`%7C`) kanıtlandı (`Gate-0: PARTIAL-PASS`). Sponsorlu karuseller `prc=` dışı kalıyor; `NOT` yok; mobil uygulama geçişi `W12` doğrulaması bekliyor. | 5–8 vitrin kategoride derin doğrulama (`TrendyolRouteStrategy`), uzun kuyrukta dürüst `prc+q` fallback, versiyonlu snapshot kill switch, haftalık regresyon kontrolü. |
| **R-02** | App Store 4.2 (*web wrapper / minimum functionality*) reddi | `3 × 5 = 15` | **HIGH** | Değer önerisi Gate-0'da hibrit bağımsız arama/düzenleme aracı olarak netleştirildi (`ADR-0004`). | Bağımsız fayda (Türkçe CQU AST, düzenlenebilir chip arayüzü, yerel SQLite geçmiş, widget, şeffaf filtre kanıtı, Review Notes). |
| **R-03** | Karmaşık Türkçe olumsuzlukta yanlış filtre / sahte `verified` | `4 × 4 = 16` | **HIGH** | **Gate-0 revizyonu:** `NOT` dışlama v1 kapsamından çıkarıldı; `not_in` her zaman `UNSUPPORTED`. `verification.py` promosyon kapısını şema düzeyinde kilitler. | Sayı/fiyat ve `OR`/`NOT` ağacı kurallara kilitli (`ML` kutup değiştiremez), golden set kapıları ve kullanıcı düzenleme akışı. |
| **R-04** | iOS/Android STT servis davranış farkları | `4 × 3 = 12` | **MEDIUM-HIGH** | **D04 durumu:** `SpeechAdapter` + `SpeechSessionController` soyutlaması ve birim testleri hazır (`T-11` async iptal & timeout korumalı); gerçek cihaz ses doğrulaması `W6`'ya kadar `VERIFY_REQUIRED`. | Ortak `SpeechAdapter` adaptörü, izin reddi sonrası metin fallback'i (`SPEECH_RECOVERY_MESSAGES`), gerçek cihaz matrisi. |
| **R-05** | Expo SDK 58 widget entegrasyonu cihazda uyumsuz | `4 × 3 = 12` *(Android Glance `actionSendBroadcast` kısıtı tespit edildi)* | **MEDIUM-HIGH** | **D04 bulgusu:** `expo-widgets@~58.0.29` iOS `widgetURL`/`Link` izole SwiftUI runtime ile destekliyor; Android Glance `enableAndroid: false` olarak güvenceye alındı (`W13` Kotlin Glance Plugin bekliyor, `VERIFY_REQUIRED`). | `heh://search?mode=voice|text` sözleşmesi izole (`deepLink.ts`); Android için W13 Kotlin `GlanceAppWidget` (`actionStartActivity`) Config Plugin (`ADR-0002`). |
| **R-06** | Hesap/gizlilik kapsamının taşması | `3 × 3 = 9` *(Zero-DB readiness ve fail-open DB probe kuruldu)* | **MEDIUM-HIGH** | Guest-first çekirdek ve `/health/ready` Zero-DB isolation çalışıyor (`db_status: not_configured/ok/degraded` ile hep `200 OK`). | Guest-first akış; yönetilen OTP/OIDC ve hesap silme W14'te izole; güvensizse V1 dışı bırakılır. |
| **R-07** | Tek geliştirici kapasitesinin (5 saat/gün) aşılması | `3 × 4 = 12` | **MEDIUM-HIGH** | W1–W4 zamanında tamamlandı. | Erken dikey dilim (`W4–W6`), 5–8 vitrin kategori sınırı, P2 özellik iptali. |
| **R-08** | CI maliyeti / iOS build limitleri | `3 × 2 = 6` | **MEDIUM** | `ci.yml` hızlı push kontrolleri + `postgres:17-alpine` readiness doğrulamasıyla aktif; native binary build yalnız gerektiğinde (`eas.json`). | Her push hafif lint/test; native binary build yalnız native config değişince. |
| **R-09** | Üçüncü taraf kullanım koşulları (scraping riski) | `2 × 5 = 10` | **MEDIUM-HIGH** | Kazıma/bot kesinlikle yok (D02–D03 tarayıcı manuel gözlem kuralıyla korundu). | Sadece izinli `https://www.trendyol.com` bağlantısı açılır; resmî ortaklık iddiası yok. |
| **R-10** | Marka `HEH` tescili / alan adı çakışması | `3 × 4 = 12` | **MEDIUM-HIGH** | Mağaza öncesi kontrol bekliyor. | TÜRKPATENT, App Store / Play Store ve alan adı araştırması; gerekirse ad değişimi planı. |
| **R-11** | KVKK / STT veri aktarımı ve log uyumsuzluğu | `3 × 5 = 15` | **HIGH** | `SecretStr` + fail-open DB loglarında `type(exc).__name__` maskeleme + `.env` izolasyonu doğrulandı. | Ham ses saklanmaz, varsayılan ham sorgu loglanmaz, aydınlatma metni ve rıza kapıları W15'te doğrulanır. |

## STOP Kuralları
1. İlk hafta mağaza URL filtreleri temel faydayı sağlamıyorsa ürün konumunu *"akıllı arama oluşturucu"* olarak daralt (**Gate-0 kararı: `PARTIAL-PASS / GO` — hibrit vitrin + `prc+q` konumlandırması, `NOT` ise `UNSUPPORTED`**).
2. Doğrulanmamış filtre UI'da `Filtre uygulandı` gösteriyorsa **release block**.
3. Kullanıcı geçmişinde/hesabında veri sızıntısı saptanırsa dağıtımı durdur.
4. Store hesap silme / gizlilik beyanları tamamlanmadan mağazaya gönderme.
