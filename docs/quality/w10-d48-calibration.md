# W10 / D48 — kalibrasyon ve inceleme kapısı

29.11.2026: D48 yazılım/deney ve inceleme güvenliği PASS. Sigmoid kalibrasyonun
kabul kapısı **GEÇMEDİ**; numeric güven ve otomatik model koşulları açılmadı.
W10 tamamlanmış veya API ML'ye geçirilmiş değildir.

## Veri ve ayırma

D46'nın kayıtlı Distil checkpoint'inden ürettiği 1.995 mention kullanıldı.
İnsan alan/span etiketleri normalize metinde tekil yüzey ankrajıyla eşlendi.
Konumu belirsiz/çakışan 24 sorgu, 87 mention'ın kalibrasyon etiketlemesinden
çıkarılmasına yol açtı. 1.908 mention etiketlenebilir kaldı. Çıkarılan ID/span
gerekçeleri JSON'da korunur; bunlara tahmini doğru/yanlış atanmadı.

625 kaynak sorgu, etiketler ve 437/94/94 üyelikleri değişmedi. Gold, parser entity
çıktısı veya model tahmininden üretilmedi; yalnız insan yüzeyinin deterministik
metin dönüşümü kullanıldı. Olası ankraj/eksik etiket sınırları
[politika belgesinde](../nlp/confidence-policy.md) açıklanır.

Dev şablon grupları önceden sabit SHA-256 paritesiyle ayrıldı. Yapısal olarak
geçerli fit tarafı 14 grup / 106 mention (96 doğru, 10 yanlış), seçim tarafı
16 grup / 119 mention içerir. Grup kesişimi sıfırdır. Testte fit/seçim yapılmadı.
Encoder W9'da dev ile seçildiği için bunlar bağımsız kabul sonuçları değildir.

## Ölçülen güven hatası

Sigmoid logit(raw_score) üzerinden C=1, class balancing olmadan öğrenildi.
Katsayı `1.0145508633860727`, intercept `-1.0772239191109918`.
10 sabit confidence bin'i, ECE, Brier ve sekiz alan/yeni aday dilimleri kaydedildi.

| Yapısal olarak geçerli mention dilimi | n | Ham Brier | Sigmoid Brier | Ham ECE | Sigmoid ECE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev fit | 106 | 0.04370 | 0.03664 | 0.03838 | 0.03017 |
| Dev seçim | 119 | 0.06568 | 0.07425 | 0.06679 | 0.05953 |
| Test (yalnız son ölçüm) | 259 | 0.04158 | 0.04956 | 0.02471 | 0.04667 |

Fit iyileşmesi seçimde genellenmedi: seçim Brier'ı kötüleşti. İki metriğin de
kötüleşmemesi koşulu sağlanmadığından sigmoid etkinleştirilmedi. Test sonucu
kararı değiştirmek veya yeni ayar aramak için kullanılmadı. “Fitted” sütunları
reddedilen dönüşümün tanı ölçümleridir; production confidence değildir.

Yeni, etiketlenebilir adaylarda tam alan+karakter eşleşmesi dev-fit 1/5,
dev-seçim 0/1, test 0/8'dir. Bu, bütün model mention'larının skoru değildir;
kuralın kaçırdığı dar ve küçük bir dilimdir. Bazı adaylar semantik olarak ilgili
olabilir fakat mevcut gold alan/tam sınır ölçütünü karşılamaz. Bu sonuç üzerine
etiketler değiştirilmedi. Yüksek toplam model skorunu yeni adaylara güven diye
taşımak doğru değildir.

## Alan eşikleri ve karar

Sadece yeni, güvenli mention'lar için en az 20 kabul ve 5 farklı şablon grubu,
precision ≥0.95 ve %95 Wilson alt sınırı ≥0.80 şartı önceden tanımlandı.
Seçim tarafında yalnız model alanında bir uygun örnek/grup vardı; diğer alanlarda
destek yoktu. Hiçbir alana eşik onayı verilmedi; hepsi null kaldı.

Global kalibrasyon onayı da false'dur. Politika; yanlış checkpoint, sayı/birim,
BIO/sınır/kesişim, belirsiz/negatif/OR kapsamı ve destek eksikliğinde insan
incelemesine gider. Skor hiçbirinde kuralı aşamaz. D47 semantik yol kapalı kalır.

| 625 sorgu / 1.995 mention replay sonucu | Sayı |
| --- | ---: |
| Tamamen aynı kalan kural grafiği | 625 |
| Kuralın kapsadığı için tekrar önerilmeyen | 1.750 |
| Manuel inceleme | 245 |
| Onaylı inceleme eşiğinden geçen | 0 |
| Eklenen aktif model koşulu | 0 |

245 inceleme: 140 sayısal, 76 geçersiz BIO, 6 güvensiz kapsam, 23 kalibrasyon
desteği eksikliği. Bunlar yeni UI kartları değildir; çevrimdışı karar durumlarıdır.
Fiyat dahil/hariç sınırları, NOT/OR, kategori/OOD, uyarı ve çözümlenemeyen metin
aynı kalmıştır. Dışa verilen karar DTO'sunda raw_score/olasılık/yüzde alanı yoktur.

## Kanıt ve doğrulama

- [Kalibrasyon/bin JSON](w10-d48-calibration.json), [625 replay JSON](w10-d48-policy-replay.json),
  [review-only politika](../nlp/confidence-policy.v1.json), [politika tanımı](../nlp/confidence-policy.md).
- Aynı etiketli girdide iki koşunun raporları ve policy JSON byte'ları birebir
  eşleşti. Dataset/prediction/manifest/checkpoint, hazırlık kodları, kalibrasyon
  kodu, uv.lock ve paket sürümleri izlenir. Ham sorgular/weights bu raporda yoktur.
- Backend Ruff format/lint, mypy, **229 test PASS**, OpenAPI/TS parity ve split
  bütünlüğü PASS. ML Ruff format/lint, **48 test PASS**.
- Test; ham skor uçları, Brier/ECE paydaları/bin'leri, sınıf/grup desteği,
  test etiket/skoru değişince fit/policy'nin aynı kalması, güvenli kapsam,
  stale policy ve 625 kayıtta kural eşitliğini kapsar.
- Frontend değişmedi; frontend, uzak CI, PostgreSQL ve gerçek telefon kabulü
  bu adımda tekrarlanmadı. Model serving hâlâ rules-only'dir.

Sonraki iş **D49 ONNX FP16/INT8 export, parity ve ablation**. D50 kararında yalnız
ölçülmüş kalite/maliyet kazancı kabul edilebilir; bu kalibrasyon sonucu modelin
otomatik üretim filtresine geçmesini desteklemiyor. Cihaz/bağımsız kabul açık kalır.
