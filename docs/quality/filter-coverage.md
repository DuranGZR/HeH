# W12 / D60 — Filtre kapsamı ve iddia denetimi

Tarih: 30.11.2026. **Yazılım/iddia politikası PASS; fiziksel provider kabulü açık.**
Snapshot `2026.11.30.1`, beş vitrin kategori, 17 canlı web senaryosu ve altı exact
SEO route kanıtı. [Makine raporu](w12-provider-gate.json), [karar](../adr/0008-provider-claims.md).

## Geliştirme kapsamı

| Alan | Web parametresine bağlandı | q/metin | Unsupported |
| --- | ---: | ---: | ---: |
| Kategori | 294 | 283 | 1 |
| Marka | 73 | 192 | 46 |
| Renk | 82 | 299 | 28 |
| Fiyat | 114 | 47 | 301 |
| Beden | 31 | 150 | 5 |
| Cinsiyet | 0 | 68 | 1 |
| Özellik | 0 | 470 | 36 |
| Çözümlenemeyen metin | 0 | 242 | 0 |
| **Toplam** | **594** | **1.751** | **418** |

625 sorgu / 2.763 M0 kriteri. Her kriter tam bir kez sınıflandırıldı; intent
değiştirilmedi. 620 sorgu partial; 623 canonical ve 2 exact SEO route kullanıldı.
301 uzun kuyruk/kategorisiz sorguda provider facet ID'si üretilmedi. Bu sınıflandırma
bağlanma kapsamıdır; altın doğruluk ölçümü veya canlı kullanıcı dağılımı değildir.
Sayılar farklı snapshot/expiry veya parser sürümünde tekrar hesaplanmalıdır.

Özellikle 301 fiyat kriterinin unsupported olması hata gizleme yoluyla düzeltilmedi:
hariç/ondalıklı sınırlar ve temsil edilemeyen ifadeler prc'ye yuvarlanmaz. Yaklaşık
bütçeler metin tercihi kalır. Ayrı marka AND'si wb OR listesine çevrilmez; NOT
desteklenmiyor diye sessizce atılmaz veya pozitif marka filtresi yapılmaz.

## Ürün kopyası

Kriter badge'leri web/mobil/metin/unsupported ayrımını korur. Query-only/UNKNOWN
bulunduğunda da CTA partial olur. Mobil doğrulama ve Sponsorlu alan sınırlaması,
mevcut `verification_notice` üzerinden sonuç ekranında görünür; aynı uyarı yinelenmez.
Kopyada teknik provider parametreleri veya kanıt hash'leri gösterilmez.

Otomatik kontroller: ortak 37 URL corpus'u backend ve istemcide aynı sonuçları
verir; URI roundtrip fuzzer, sınır/NOT/AND/OR ve fallback testleri PASS. Bunlar
provider'ın her ürününün koşulu sağladığını iddia etmez. Gerçek uygulamaya gidiş,
geri dönüş, iOS/Android seçili filtre ve kullanıcı cihazındaki son görünüm
`VERIFY_REQUIRED` kalır.

Tekrar üretim (`backend/`): `uv run python -m scripts.verify_provider_gate`.
Yeni kanıt yazımı: `--output <yeni-json-yolu>`; önceki dosya üzerine yazılmaz.
CI kaynak/paket hash'ini ve kapsam invariant'larını kontrol eder; canlı siteye
istek göndermez. Güncel proof expiry geçmişse script web_proof alanını stale
raporlar; runtime UNKNOWN/query-only fallback'i korur.
