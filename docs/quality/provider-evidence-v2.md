# W12 / D56–D59 — Provider kanıtı v2

Tarih: 30.11.2026. **Canlı web ayağı PASS; fiziksel uygulama VERIFY_REQUIRED.**

17 canlı browser senaryosu: beş vitrin kategori için üçer kombine senaryo, ayrıca
açık üst fiyat sınırı ve uzun kuyruk q+prc. Selected checkbox/renk ve fiyat input
durumları doğrudan okundu. URL veya ürün başlığı tek başına kanıt sayılmadı.

[Ham DOM kontrol kayıtları](../../evidence/W12/browser-observations.json),
[toplama/oturum notu](../../evidence/W12/README.md), [kapsam](filter-coverage.md).

| Senaryo | Kategori | Seçili kontroller | Fiyat input min / max | Kaynak |
| --- | --- | --- | --- | --- |
| w12-headphones-full | bluetooth_kulaklik | Bluetooth Kulaklık, JBL, Sony, Siyah | 0 / 6000 | [Canlı URL](https://www.trendyol.com/sr?wc=108626&wb=795%2C102285&wcl=14&prc=0-6000) |
| w12-coat-full | erkek_mont | Mont, Mavi, Erkek, M, Siyah | 0 / 3000 | [Canlı URL](https://www.trendyol.com/sr?wc=118&wg=2&wb=43&wcl=14&vr=size%7Cgroup-m&prc=0-3000) |
| w12-shoes-full | spor_ayakkabi | Spor Ayakkabı, Nike, Puma, 42, Siyah | 1000 / 4000 | [Canlı URL](https://www.trendyol.com/sr?wc=109&wb=160%2C44&wcl=14&vr=size%7C42&prc=1000-4000) |
| w12-laptop-or-price | laptop | Laptop, LENOVO, ASUS | 20000 / 30000 | [Canlı URL](https://www.trendyol.com/sr?wc=103108&wb=102323%2C101606&prc=20000-30000) |
| w12-phone-full | cep_telefonu | Cep Telefonu, Samsung, Apple, Siyah | 15000 / 40000 | [Canlı URL](https://www.trendyol.com/sr?wc=103498&wb=794%2C101470&wcl=14&prc=15000-40000) |
| w12-coat-combined-facet | erkek_mont | Mont, Mavi, Erkek, Siyah | boş / boş | [Canlı URL](https://www.trendyol.com/mavi-siyah-erkek-mont-x-b43-r14-g2-c118) |
| w12-coat-color-facet | erkek_mont | Mont, Erkek, Siyah | boş / boş | [Canlı URL](https://www.trendyol.com/siyah-erkek-mont-x-r14-g2-c118) |
| w12-headphones-single | bluetooth_kulaklik | Bluetooth Kulaklık, Sony | boş / boş | [Canlı URL](https://www.trendyol.com/sony-bluetooth-kulaklik-x-b795-c108626) |
| w12-headphones-or-price | bluetooth_kulaklik | Bluetooth Kulaklık, JBL, Sony | 0 / 6000 | [Canlı URL](https://www.trendyol.com/sr?wc=108626&wb=795%2C102285&prc=0-6000) |
| w12-shoes-single | spor_ayakkabi | Spor Ayakkabı, Nike | boş / boş | [Canlı URL](https://www.trendyol.com/nike-spor-ayakkabi-x-b44-c109) |
| w12-shoes-or-price | spor_ayakkabi | Spor Ayakkabı, Nike, Puma | 1000 / 4000 | [Canlı URL](https://www.trendyol.com/sr?wc=109&wb=44%2C160&prc=1000-4000) |
| w12-laptop-single | laptop | Laptop, LENOVO | boş / boş | [Canlı URL](https://www.trendyol.com/lenovo-laptop-x-b102323-c103108) |
| w12-laptop-asus-price | laptop | Laptop, ASUS | 20000 / 30000 | [Canlı URL](https://www.trendyol.com/sr?wc=103108&wb=101606&prc=20000-30000) |
| w12-phone-or-price | cep_telefonu | Cep Telefonu, Samsung, Apple | 15000 / 40000 | [Canlı URL](https://www.trendyol.com/sr?wc=103498&wb=794%2C101470&prc=15000-40000) |
| w12-phone-single | cep_telefonu | Cep Telefonu, Samsung | boş / boş | [Canlı URL](https://www.trendyol.com/samsung-cep-telefonu-x-b794-c103498) |
| w12-price-open-upper | erkek_mont | Mont, Erkek | 2000 / boş | [Canlı URL](https://www.trendyol.com/sr?wc=118&wg=2&prc=2000-*) |
| w12-long-tail-price | sirt_cantasi | Sırt Çantası | 0 / 1500 | [Canlı URL](https://www.trendyol.com/sr?q=s%C4%B1rt+%C3%A7antas%C4%B1&prc=0-1500) |

## D56 registry ve D57 route kapsamı

Snapshot 2026.11.30.1: her doğrulanmış girdide kayıt referansı, SHA256, gerçek
verified_at ve en çok yedi günlük expiry. Kanıt pakete dahil; Docker root repo
evidence klasörüne ihtiyaç duymaz. Root/paket eşliği CI ile kontrol edilir.
Kapalı, gelecekte başlayan veya stale mapping UNKNOWN/query-only olur; hash,
platform, kategori/ID/etiket uyuşmazlığı startup hatasıdır. Mobile kanıtı olmayan
veri FILTER_VERIFIED olamaz. Aynı alandaki tekrarlı mapping key/yanlış pool paramı reddedilir.

Altı exact SEO proof: Sony kulaklık, Nike ayakkabı, Lenovo laptop, Samsung telefon,
siyah erkek mont ve Mavi+siyah+erkek mont. Başka tekil veya kombine SEO yolu
türetilmez; kanıtlı canonical parametrelerle /sr kullanılır. Kapalı route yalnız
routing seçeneğini kapatır; hâlâ geçerli olan canonical facet kanıtını uydurmaz/silmez.

## D58 ve fiziksel kabul

Backend/istemci 37 ortak URL örneğini aynı değerlendirir. Host/scheme, açık 443
portu, trailing-dot/encoded authority, CRLF, duplicate/encoded duplicate query
key, ASCII dışı ID, çift -x-, tekrar eden facet türü ve kategori eksikliği reddedilir.
Query encoding için 120 örnekli property fuzzer vardır. HTTPS native handler
başarısızsa aynı allowlisted HTTPS URL browser fallback olur; custom scheme açılmaz.

Gerçek iOS/Android uygulamasında seçili filtre, geri dönüş, izin/lifecycle veya
universal link kanıtı toplanmadı. Kullanıcı kararıyla fiziksel testler tüm kodlama
sonundadır. D59 web tamamlandı; app/mobile ve tam Provider Gate açık kalır.
İki Firecrawl oturumu da stop confirmation ile kapatıldı. Sonraki kontrol failed
mapping için enabled=false/UNKNOWN kullanır; gözlem yapmadan tarih uzatılmaz.
