# ADR-0004: Gate-0 Değerlendirmesi ve v1 Değer Önerisi Kararı

- **Tarih**: 2026-11-24 (W1 / D05)
- **Durum**: Accepted — **Gate-0 Kararı: `PARTIAL-PASS` (`GO` — Hibrit Değer Önerisi ve Kapsam Revizyonları ile)**

---

## 1. Gate-0 Kriterleri ve İlk Hafta Kanıt Özeti

Master Plan Bölüm 02 ve Bölüm 18 uyarınca `Gate-0` değerlendirmesi şu soruyu yanıtlar:
*"Trendyol bağlantıları en az 3 vitrin kategoride hem `/sr?...` hem SEO `-x-` rotasında kanıtlı filtreleme sağlayabiliyor mu; v1 ürün konumlandırması `'verified filters'` mı, `'query helper'` mı olmalı?"*

### Ölçülen W1 Kanıtları (`D01–D05`)

1. **Sağlayıcı URL / Filtre Matrisi (`D02` + `D03`, 5 Vitrin Kategori, 18 Kanıt Kaydı)**
   - Hedeflenen en az `3` vitrin kategori eşiği aşılarak **`5` kategori** gerçek tarayıcı + taze yeniden yükleme (`fresh reload`) ile test edildi (`erkek_mont`, `bluetooth_kulaklik`, `spor_ayakkabi`, `laptop`, `cep_telefonu`):
     - **Rotalar**: Hem tekil SEO path (`/{slug}-x-b{id}-c{cat}`, `/{slug}-x-r{id}-g{g}-c{cat}`) hem çoklu `/sr?...` rotası doğrulandı.
     - **Fiyat (`prc=`)**: Kapalı aralıklar (`0-3000`, `1500-3000`, `1000-4000`, `0-6000`, `20000-30000`, `15000-40000`) ve yalnız alt sınır (`prc=2000-*`) kalıcı çalıştı.
     - **Tekli ve Çoklu Marka `OR` (`wb=`)**: Virgül (`%2C`) ile birleşik `wb=` gerçek mantıksal `OR` üretti (`Sony` `68+` iken `Sony + JBL` `wb=102285%2C795` ile `263+` ürün).
     - **Renk (`wcl=`) & Beden (`vr=`)**: `wcl=14` (Siyah) giyim, ayakkabı, kulaklık ve cep telefonunda ortak çalıştı; `vr=size%7Cgroup-m` (`M`) ve `vr=size%7C42` (`42`) korundu.
     - **Kombine Kalıcılık**: 5 kategorinin tamamında 3–5 filtre tek linkte sıfırdan açılışta eksiksiz seçili kaldı.
   - **Saptanan Kısıtlar ve Başarısız Alanlar**:
     1. **Negatif Dışlama (`NOT` / "olmasın" / "hariç") Yok (`UNSUPPORTED`)**: Trendyol yan menüsünde ve URL şemasında hariç tutma parametresi yoktur; negatif şartlar kesinlikle otomatik filtreye çevrilemez.
     2. **Sponsorlu Karuseller**: Sayfa içi sponsorlu bloklar `prc=` aralığı dışında sonuç gösterebilmektedir; UI bunu `verification_notice` ile açıkça bildirmelidir.
     3. **Gerçek Mobil Cihaz Boşluğu (`VERIFY_REQUIRED`)**: `D02`–`D03` kanıtları web tarayıcı oturumundan geldiği için durumları dürüstçe `WEB_VERIFIED_PENDING_MOBILE` seviyesinde tutulmuştur; `FILTER_VERIFIED` terfisi için `W12`'de iOS/Android Trendyol uygulamasına evrensel link geçişi fiziksel cihazda doğrulanmalıdır.

2. **Mobil Native Feasibility (`D04`, Expo SDK 58)**
   - `expo-widgets@~58.0.29` iOS `WidgetKit` için `widgetURL`/`Link` desteklerken, Android `Glance` tarafında `actionSendBroadcast` kullandığından soğuk başlatmada (`cold start`) Kotlin `actionStartActivity` fallback riski (`ADR-0002`) kayıt altına alındı.
   - `expo-speech-recognition@~58.0.1` üzerine tek aktif oturum kilidi (`ALREADY_ACTIVE`), izin-öncesi kontrol ve arka plan kesmesi (`AT-19`) kuruldu; fiziksel mikrofon testi `VERIFY_REQUIRED`.

3. **Backend Zero-DB Hot Path & Yerel PostgreSQL 17 (`D01`, `D05`)**
   - `infrastructure/docker-compose.yml` ile `postgres:17-alpine` yerel geliştirme ortamı tanımlandı.
   - `/api/v1/health/ready` uç noktası opsiyonel PostgreSQL `SELECT 1` kontrolünü (`db_status: not_configured | ok | degraded`) fail-open çalıştırırken misafir arama çekirdeğini her koşulda `200 OK` (`status: ok`) ayakta tutar.

---

## 2. Gate-0 Nihai Kararı: `PARTIAL-PASS`

- **Neden `BLOCKED` değil?** 5 vitrin kategorinin tamamında fiyat, kategori, cinsiyet, çoklu marka `OR`, renk ve beden filtreleri `/sr?...` üzerinde taze yüklemede kalıcı çalıştı (`17/18` pozitif web gözlemi PASS; yalnız var olmayan `NOT` `UNSUPPORTED`).
- **Neden tam koşulsuz `PASS` değil `PARTIAL-PASS`?**
  1. Fiziksel iOS/Android cihaz üzerinde Trendyol native uygulama açılışı (`WEB_VERIFIED_PENDING_MOBILE` -> `FILTER_VERIFIED`), Expo dev build widget tap ve `tr-TR` STT testleri Windows ortamında donanım yokluğu nedeniyle `VERIFY_REQUIRED` durumundadır.
  2. Trendyol `NOT` dışlamasını URL düzeyinde desteklemediği için `"her söyleneni bire bir filtreler"` iddiası teknik olarak geçersizdir.

---

## 3. v1 Değer Önerisi Kararı: Hibrit Model ("Vitrin Kanıtlı Filtre + Dürüst Arama Yardımcısı")

Saf **"yalnız `%100 verified filters`"** iddiası `NOT` dışlamaları ve uzun kuyruk kategori öznitelikleri (`RAM`, `Hz`, `panel tipi` vb.) nedeniyle kullanıcıyı yanıltır; saf **"düz `query helper`"** yaklaşımı ise 5 vitrin kategoride kanıtlanmış gerçek `OR` marka, fiyat, renk ve beden filtreleme değerini çöpe atar.

**Seçilen v1 Ürün Konumlandırması:**
1. **5–8 Vitrin Kategoride Kanıtlı Filtre Uygulama:** Doğrulanmış kategorilerde (`wc`, `wg`, `prc`, `wb` `OR`, `wcl`, `vr`) kurallı kriterler URL parametresine çevrilir ve yalnız iOS+Android kanıtı tamamlanınca `FILTER_VERIFIED` rozeti alır (aksi hâlde `WEB_VERIFIED_PENDING_MOBILE` / `QUERY_ONLY`).
2. **Uzun Kuyrukta Dürüst `prc + q` Fallback:** Kataloğu doğrulanmamış kategorilerde yalnızca deterministik `prc=` fiyat aralığı + normalize arama sorgusu (`q=`) uygulanır; diğer ölçütler `"Metinle arandı"` (`QUERY_ONLY`) olarak etiketlenir.
3. **`NOT` ve Desteklenmeyen Ölçütlerde Şeffaf Red (`UNSUPPORTED`):** `"Nike olmasın"`, `"beyaz hariç"` gibi negatif kurallar ve eşlenemeyen teknik öznitelikler asla sessizce düşürülmez veya pozitif filtreye dönüştürülmez; chip üstünde **`Uygulanamadı`** gösterilip kullanıcıya düzenleme imkânı verilir.
4. **Sponsorlu Sonuç Bildirimi:** Önizlemede fiyat aralığı seçiliyken bile *"Trendyol'daki Sponsorlu alanlar fiyat filtresi dışında kalabilir"* notu gösterilir.

---

## 4. Başarısız / Kısmi Riskler İçin Zorunlu Kapsam Revizyonları

1. **`NOT` Filtresi v1 Pazarlama Sözünden Çıkarıldı:** `not_in` çıktısı her zaman `UNSUPPORTED` kalacak (`domain/verification.py` şema kilidi korunur); gelecekte provider API/URL desteği çıkmadıkça otomatik `NOT` vaadi verilmez.
2. **İlk Sürüm Kategori Sınırı Kilitlendi:** v1 yalnız `5–8` yüksek hacimli vitrin kategoride tam facet desteği hedefler; uzun kuyrukta sahte güven vermek yerine `prc + q` akışına yönlendirir.
3. **Android Widget Güvenlik Ağı (`W13`):** `expo-widgets@58.0.29` Android `Glance` soğuk başlatma sınırı nedeniyle `W13` başında gerçek Android cihazda başarısızlık gözlenirse vakit kaybetmeden Kotlin `actionStartActivity` Config Plugin fallback'ine geçilir (`ADR-0002`).
4. **Fiziksel Cihaz Kapısı Zorunluluğu (`W6` & `W12`):** `W6`'da STT ve `W12`'de mobil Trendyol deep-link geçişi gerçek iOS+Android cihazda doğrulanmadan hiçbir filtre `FILTER_VERIFIED` etiketlenmez (Stop Kuralı #2).

---

## 5. Geri Alma / Durdurma Kriteri

- Eğer `W12` gerçek iOS+Android cihaz testlerinde Trendyol mobil uygulaması `/sr?...` query parametrelerini düşürürse (`mobile_ok = False`), ürün kapsamı derhâl kod kırılmadan saf **"Akıllı Türkçe Kriter Ayrıştırıcı + Fiyat & Arama Bağlantısı (`prc + q`)"** moduna çekilir (`verification_status` snapshot bayrağıyla sıfır UI yalanı).

## İlgili Belgeler
- [trendyol-matrix-v0.md](../quality/trendyol-matrix-v0.md)
- [d04-native-feasibility.md](../quality/d04-native-feasibility.md)
- [0002-native-widgets.md](./0002-native-widgets.md)
- [0003-speech.md](./0003-speech.md)
- [risk-register.md](../risk-register.md)
