# ADR-0008 — Provider kanıtı, routing yetkisi ve ürün iddiaları

Tarih: 30.11.2026, W12/D60. Durum: **Yazılım/web politikası kabul edildi;
fiziksel uygulama/provider kabulü VERIFY_REQUIRED.**

## Karar

- URL'nin güvenli olması, provider'ın filtreyi uyguladığını kanıtlamaz. Filtre
  kanıtı, URL'den veya ürün başlıklarından çıkarılmaz; seçili checkbox/renk ve fiyat
  input'ları gözlenir. Güncel W12 verisi hesap çerezi olmayan, Türkiye bölgesindeki
  Firecrawl tarayıcısından 17 canlı gözlemdir; gerçek iOS/Android uygulaması değildir.
- Mapping girdisi kanıt kaydı + SHA256 + zaman + expiry taşır. Snapshot checksum'u
  ve paketlenmiş kanıt dosyası birlikte doğrulanır; root/paket kopya eşliği CI'da
  kontrol edilir. Bunlar bütünlük kontrolüdür, bağımsız dijital imza değildir.
- Kanıt süresi en çok yedi gündür. Kapalı, gelecekte başlayan veya süresi dolan
  mapping uygulanmaz; capability UNKNOWN olur. Startup'ta bozuk hash, yanlış
  kategori/ID/etiket ya da sahte mobil promotion açık hata verir. Hot path DB veya
  provider ağı kullanmaz; tarih/disabled kontrolü her çözümde devam eder.
- Aynı alandaki tek `in` kriteri OR olabilir; ayrı kriterler AND'dir. AND/NOT
  provider OR'sine dönüştürülmez. NOT desteklenmiyorsa AST korunur, unsupported
  gösterilir; dışlanan marka q içinde pozitif aramaya çevrilmez.
- Kesin dahil/tam lira fiyat sınırları kanıtlı `prc` biçimine bağlanabilir.
  Hariç/ondalıklı sınır yuvarlanmaz; yaklaşık bütçe kesin filtreye çevrilmez.
  Açık üst sınır `2000-*` ayrıca canlı fiyat input'larıyla kontrol edilmiştir.
- `-x-` SEO yolu yalnız tam gözlenmiş kategori/marka/renk/cinsiyet birleşimi için
  kullanılabilir. Tekil facet kanıtlarından yeni bir SEO birleşimi türetilmez.
  Tam route kanıtı yoksa kanıtlı `/sr` parametrelerine dönülür. Uzun kuyrukta
  kategori/facet ID'si uydurulmaz; desteklenen fiyat + q kullanılır.
- İstemci ve backend aynı URL test corpus'unu kullanır: HTTPS + tam allowlist host,
  tek `-x-`, benzersiz facet türleri ve kategori sonu, query allowlist'i, ASCII
  ID'ler, duplicate parametre ve control/authority parser farklarının reddi.
  Uygulamaya geçiş HTTPS universal link/OS handler ile denenir; custom scheme
  üretilmez ve fallback aynı güvenli HTTPS URL'sidir. Gerçek OS davranışı cihazda bekler.

## Kullanıcıya ne söylenebilir?

`WEB_VERIFIED_PENDING_MOBILE`: **Web doğrulandı**, mobil kontrol bekliyor.
`FILTER_VERIFIED` ancak hem web hem fiziksel uygulama kanıtı varsa kullanılabilir;
W12 kaynakları bunu vermez. `QUERY_ONLY/UNKNOWN`: **Arama metninde**.
`UNSUPPORTED`: **Uygulanamadı**. Bu gruplar veya partial/critical uyarı varsa CTA
**Kısmi aramayı aç** der; “tüm filtreler uygulandı” iddiası üretilmez.

Mevcut API verification notice'u görünür biçimde sunulur; mobil kontrol ve
Sponsorlu alanların fiyat aralığı dışında olabileceği saklanmaz. Aynı not mevcut
uyarıda görünüyorsa yinelenmez. URL'nin q içinde bir kelime taşıması exact filtre
veya tüm ürünlerin o koşulu sağladığı iddiası değildir.

## Sonuç ve açık kapı

625 geliştirme sorgusunda 2.763 kriter birer kez sınıflandırıldı: 594 web parametresi,
1.751 metin ve 418 unsupported. Bu sayımlar precision/recall, canlı trafik kapsamı
veya bağımsız ürün kabulü değildir. [Kapsam](../quality/filter-coverage.md),
[web kanıtı](../quality/provider-evidence-v2.md), [haftalık kapı](../quality/w12-provider-gate.md).

Fiziksel telefon testleri kullanıcının kararıyla kodlama sonundadır. D59'un web
ayağı tamamdır; app/mobile signoff ve genel yayın kapısı açık kalır. Başarısız
mapping `enabled=false`/UNKNOWN yapılır; yeni gözlem olmadan tarih yenilenmez.
