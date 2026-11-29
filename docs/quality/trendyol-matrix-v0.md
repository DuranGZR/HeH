# Trendyol URL Filtre Matrisi v0 (W1 / D02 + D03)

- **Tarih:** 2026-11-24
- **Kapsam:** W1 / D02–D03 — 5 Vitrin Kategoride Fiyat, Rota, Marka, Çoklu Marka (`OR`), Renk, Beden, Kombine Kalıcılık ve Negatif (`NOT`) Davranışı
- **Yöntem:** Kazıma/bot olmadan gerçek tarayıcı oturumunda manuel URL açılışı ve taze yeniden yükleme (`fresh reload`) kontrolü; şema kilidi [verify_filter_matrix.py](../../backend/scripts/verify_filter_matrix.py).
- **Dürüstlük İlkesi:** Master Plan Bölüm 08 gereği `FILTER_VERIFIED` statüsü hem web hem gerçek mobil uygulama geçiş kanıtı gerektirir. D02/D03 yalnız web doğrulaması içerdiğinden çalışan tüm filtreler `WEB_VERIFIED_PENDING_MOBILE`, var olmayan negatif dışlamalar ise `UNSUPPORTED` olarak işaretlenmiştir.

## Vitrin Kategori Matrisi v0 (5 Vitrin Kategori Tamamlandı)

| Kategori (`wc`) | Fiyat (`prc=`) | Marka / Çoklu Marka `OR` (`wb=`) | Renk (`wcl=`) | Beden (`vr=`) | Negatif (`NOT`) | Kombine Reload | Genel Durum |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Erkek Mont** (`wc=118`, `wg=2`) | `0-3000`, `1500-3000`, `2000-*` PASS | Mavi (`wb=43`) PASS | Siyah (`wcl=14` & `-x-r14`) PASS | `M` (`vr=size%7Cgroup-m`) PASS | Yok (`UNSUPPORTED`) | 4 filtre birlikte PASS | `WEB_VERIFIED_PENDING_MOBILE` |
| **Bluetooth Kulaklık** (`wc=108626`) | `0-6000` PASS | Sony (`-x-b795`), Sony+JBL OR (`wb=102285%2C795`, `68+ -> 263+`) PASS | Siyah (`wcl=14`) PASS | N/A | Yok (`UNSUPPORTED`) | 4 filtre birlikte PASS | `WEB_VERIFIED_PENDING_MOBILE` |
| **Spor Ayakkabı** (`wc=109`) | `1000-4000` PASS | Nike+Puma OR (`wb=160%2C44`) PASS | Siyah (`wcl=14`) PASS | `42` (`vr=size%7C42`) PASS | Yok (`UNSUPPORTED`) | 5 filtre birlikte PASS | `WEB_VERIFIED_PENDING_MOBILE` |
| **Laptop** (`wc=103108`) | `20000-30000` PASS | LENOVO+ASUS OR (`wb=102323%2C101606`) PASS | `[Test edilmedi]` | N/A | Yok (`UNSUPPORTED`) | 3 filtre birlikte PASS | `WEB_VERIFIED_PENDING_MOBILE` |
| **Cep Telefonu** (`wc=103498`) | `15000-40000` PASS | Samsung+Apple OR (`wb=794%2C101470`) PASS | Siyah (`wcl=14` swatch) PASS | N/A | Yok (`UNSUPPORTED`) | 4 filtre birlikte PASS | `WEB_VERIFIED_PENDING_MOBILE` |

<a id="d02-gozlemler"></a>
## D02 Bulguları (Fiyat ve Temel Rota)

- **Üst sınır ve kapalı aralık (`prc=0-3000`, `1500-3000`, `1000-4000`, `0-6000`, `20000-30000`, `15000-40000`)**: Doğrudan URL açılışında `Fiyat` akordeonu otomatik doluyor ve organik liste aralığa uyuyor.
- **Yalnız alt sınır (`prc=<min>-*`)**: Sadece `En Az = 2000` girildiğinde `prc=2000-*` üretiliyor ve taze yeniden yüklemede korunuyor.
- **Sponsorlu Alan Uyarısı**: Sayfa üstü/arası **Sponsorlu** marka mağaza karuselleri `prc=` aralığı dışında ürün gösterebiliyor; ürün bildirimi (`verification_notice`) bunu açıkça belirtmelidir.

<a id="d03-gozlemler"></a>
## D03 Bulguları (Marka, Çoklu Marka `OR`, Renk, Beden, Kombine ve `NOT`)

### 1. Keşfedilen Kesin Trendyol URL Parametre Grameri
- **Tekli filtre + kategori SEO yolu (`VerifiedFacetPathStrategy`)**:
  - Tek marka + kategori: `/{marka}-{kategori}-x-b{brandId}-c{catId}` (örn. `/sony-bluetooth-kulaklik-x-b795-c108626`).
  - Tek renk + cinsiyet + kategori: `/{renk}-{cinsiyet}-{kategori}-x-r{colorId}-g{genderId}-c{catId}` (örn. `/siyah-erkek-mont-x-r14-g2-c118`).
- **Çoklu marka `OR` veya birden fazla filtre birleşimi (`CanonicalSearchQueryStrategy` -> `/sr?...`)**:
  - **Marka / `OR` (`wb=`)**: Tek `wb` parametresinde virgülle (`%2C`) ayrılmış ID listesi (**tekrarlanan `wb=` değil**). Örn. `wb=102285%2C795` (JBL + Sony). Sony tek başına `68+ Ürün` iken `Sony + JBL` `263+ Ürün` getirerek gerçek `OR` birleşimi olduğunu kanıtladı.
  - **Renk (`wcl=`)**: Siyah rengi hem giyim/ayakkabıda hem kulaklık ve cep telefonunda aynı ID ile (`wcl=14`) kodlanır.
  - **Beden (`vr=`)**: Pipe (`|` -> `%7C`) ile kodlanır; giyim gruplu beden `vr=size%7Cgroup-m` (`M`), ayakkabı numarası `vr=size%7C42` (`42`).
  - **Kategori (`wc=`) ve Cinsiyet (`wg=`)**: `wc=118` (Mont), `wc=109` (Spor Ayakkabı), `wc=108626` (Bluetooth Kulaklık), `wc=103108` (Laptop), `wc=103498` (Cep Telefonu), `wg=2` (Erkek).

### 2. Kombine Filtre Kalıcılığı (Fresh Reload)
- Test edilen **tüm 5 vitrin kategoride**, 3 ila 5 filtrenin birlikte yer aldığı kombine `/sr?...` bağlantıları sıfırdan taze açıldığında **tüm filtreler ekranda seçili/dolu kaldı** (`unselected_filters: none`):
  - Bluetooth Kulaklık: `Sony + JBL + Siyah + 0-6000` (`58+ Ürün`)
  - Erkek Mont: `Mavi + Siyah + M Beden + 0-3000` (`14+ Ürün`)
  - Spor Ayakkabı: `Nike + Puma + Siyah + 42 Numara + 1000-4000` (`749+ Ürün`)
  - Laptop: `LENOVO + ASUS + 20000-30000` (`68+ Ürün`)
  - Cep Telefonu: `Samsung + Apple + Siyah + 15000-40000` (`134+ Ürün`)

### 3. Negatif Dışlama (`NOT` / "olmasın" / "hariç") Davranışı
- Trendyol yan menüsünde `Marka` veya `Renk` için herhangi bir hariç tutma (`NOT`) kutucuğu veya URL parametresi bulunmamaktadır.
- **Sonuç**: *"Nike olmasın"* veya *"beyaz hariç"* gibi tüm `not_in` koşulları kesinlikle **`UNSUPPORTED`** olarak raporlanmalıdır; asla pozitif filtreye veya sessiz yok saymaya dönüştürülmez.

## D03 Go / No-Go Notu

- **Durum:** **`GO (KOŞULLU — WEB KANITLI)`**
- **Gerekçe:** Fiyat (`prc=`), kategori (`wc=`), cinsiyet (`wg=`), tekli/çoklu `OR` marka (`wb=`), renk (`wcl=`) ve giyim/ayakkabı beden (`vr=`) filtreleri `/sr?...` üzerinde deterministik ve kombine biçimde çalışıyor. Başarısız/desteklenmeyen iki alan ise ürün vaadini dürüst kılarak yönetilebiliyor: (1) Negatif dışlamalar (`UNSUPPORTED`), (2) Sponsorlu karusellerin fiyat filtresi dışında kalması (`verification_notice`).
- **Sonraki Adım (D04 / D05 / W12):** `D04`'te Expo SDK 58 widget + STT fizibilitesi sınanacak, gerçek cihazlarda Trendyol mobil uygulamasına geçiş davranışının web sonuçlarıyla eşleşip eşleşmediği `D05` ve `W12`'de tamamlanarak kayıtlar `FILTER_VERIFIED` seviyesine yükseltilecektir.

## Kanıt Dosyaları
- [d02-url-observations.json](../../evidence/W1/d02-url-observations.json) (`7` kayıt)
- [d02-laptop-prc-20000-30000.png](../../evidence/W1/d02-laptop-prc-20000-30000.png) (`D02` laptop fiyat filtresi ekran kanıtı)
- [d03-url-observations.json](../../evidence/W1/d03-url-observations.json) (`11` kayıt)
- [d03-kulaklik-sony-jbl-0-6000.png](../../evidence/W1/d03-kulaklik-sony-jbl-0-6000.png) (`Sony + JBL + 0-6000` taze yeniden yükleme kanıtı)
