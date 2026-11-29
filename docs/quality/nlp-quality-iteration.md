# NLP doğruluk iyileştirmesi — 29.11.2026

Plan notu: bu raporun ardından kullanıcı S00–S12 planını iptal edip eski W/D
planını yeniden etkinleştirdi. Aşağıdaki S01 atıfları yalnız çalışma tarihçesidir;
bu NLP/veri düzeltmeleri W4 / D16–D20 ve W7–W8 / D31–D40 kapsamında korunur.

Kapsam: kullanıcının mevcut NLP'yi iyileştirme talebiyle S01 kritik kurallarına
devam edildi. Yeni model eğitimi, provider filtresi veya ürün kabulü eklenmedi.
Parser 1.1.1; ontoloji 1.1.0; AST 2.0.0; split manifest 1.2.0.

## Yapılan düzeltmeler

- Kategori eşleştirmesi, kategori içindeki açık `kablosuz`, `bluetooth`,
  `kulak üstü`, `kulak içi` özelliklerini artık kapatmıyor. Kategori anahtarından
  söylenmeyen özellik türetilmiyor; özellik kendi metin span'inden çıkarılıyor.
- Dışlanan kategori içindeki özellikler de dışlanıyor. AST, `/parse` URL'si ve
  negatif terimlerin pozitif aramaya sızmaması regresyon testinde denetleniyor.
- `su almayan` açık ifadesi `su_gecirmez` olarak tanınıyor. Bilinmeyen ifade
  koruma testi hâlâ bilinmeyen `rüzgar kesen` ifadesiyle aynı sözleşmeyi denetliyor.
- Tek başına kalan `hem`, önceki pozitif kriteri negatif yaparak çelişkiyi
  gizleyemiyor. Çözümlenemeyen kapsam `abstain` olarak kalıyor. Dengeli
  `hem Sony hem JBL istemiyorum` iki markayı da dışlamaya devam ediyor.
- Çelişki ve OOD için pozitif sınıf precision/recall ve örnek sayısı raporlanıyor.
  Çelişkide abstain sayısı ayrı; güvenli vazgeçme exact-match yerine sayılmıyor.
  Her sorguya 'çelişki yok/OOD yok' diyen bozuk dedektör testi recall=0 bekliyor.
- Anotasyon manifesti ontoloji sürümünü sabit eski değer yerine gerçek sürümden alıyor.

## Etiket incelemesi ve koruma

Önceki veride `bluetooth kulaklık` bazen yalnız kategori, bazen ayrı açık özellik
olarak etiketliydi. Parser çıktıları etikete kopyalanmadı. Önceden belirlenen
yedi literal niteleyici (`bluetooth`, `blutut`, `kablosuz`, `kulak üstü`,
`kulaküstü`, `kulak içi`, `kulakiçi`) mevcut pozitif kategori span'lerinde
incelendi. 50 kayıtta niteleyici ayrı attribute, ürün başlığı kategori oldu.
Bu sistematik semantik inceleme bağımsız insan anotasyon onayı iddiası taşımaz.

- Kayıt bazında önce/sonra ve gerekçe: `nlp-attribute-label-review.json`.
- Önceki dört kaynak: `data/annotations/archive/v1.1-pre-attribute-review/`.
- Önceki manifestler: `data/manifests/archive/v1.1-pre-attribute-review/`.
- Sorgu, ID, provenance, fiyat/NOT etiketleri ve 437/94/94 split üyelikleri değişmedi.
  Offset/çakışma/manifest/sızıntı kontrolleri yeniden çalıştırıldı.
- Golden 227 ve S01 72 sorgusu değiştirilmedi. Nihai bağımsız kabul seti gerekli.

## Aynı etiketlerle önce/sonra

`nlp-iteration-comparison.json`, aynı 188 geliştirme sorgusunun eski/yeni
etiket × eski/yeni parser sonuçlarını ayrı saklar. Önceki parser bu işin
değişiklikleri geri alınarak süreç içinde yeniden oluşturuldu; Git'teki eski
commit, çalışma öncesindeki yerel değişikliklerin yerine kullanılmadı.

| Aynı düzeltilmiş etiketler üzerinde metrik | Önceki parser | Yeni parser |
| --- | ---: | ---: |
| Temel alanlar micro F1 | 0.9673 | 0.9730 |
| Özellik F1 | 0.8972 | 0.9915 |
| Ölçülen tüm alanların tam eşleşmesi | 140/188 (%74,47) | 149/188 (%79,26) |
| Çelişki recall | 13/14 | 14/14 |
| Çelişki precision | 1.0000 | 1.0000 |
| Etiketli çelişkilerde abstain | 13/14 | 14/14 |
| NOT tam eşleşmesi | 177/188 | 177/188 |
| NOT micro F1 | 0.8308 | 0.8125 |
| Negatiften pozitif kritere sızıntı | 0 | 0 |

NOT F1 düşüşü saklanmadı: daha önce kaçan çelişkide `kablolu` kriterinin
pozitif ve negatif kopyaları güvenli biçimde bastırılıyor; altın kayıt her iki
kopyayı da bekliyor. Tam alan skoru bu tasarım farkını hata saymaya devam eder.
Eski etiketlerle de yeni parser'ın temel F1'i 0.9709'dan 0.9692'ye düşer;
eksik özellik etiketlerinin etkisi bu nedenle ayrı gösterildi. Farklı etiket
sürümlerindeki skorlar doğrudan başarı artışı olarak karşılaştırılmamalıdır.

## Doğrulama ve sınırlar

`test_nlp_quality_iteration.py` kategori/özellik/NOT/scope, URL güvenliği ve
etiket kayıt bütünlüğünü denetler. W8 regresyon eşikleri temel F1 >=0.97,
özellik F1 >=0.98, etiketli çelişkilerde precision/recall=1 ve güvenli abstain
olarak güçlendirildi. Bunlar bu geliştirme korpusunun regresyon koşullarıdır.

Backend biçim/lint/mypy, unit/property/golden testleri, API sözleşmesi,
veri/split, S01 regresyonu ve frontend kalite kapısı çalıştırılır. Güncel tam
metrikler `nlp-w8-gate.md` içindedir. TestClient süresi cihaz/ağ/yük ölçümü değildir.

Çalıştırılan kontroller: backend 178 test PASS (4 PostgreSQL entegrasyonu
çalıştırılmadı); Ruff format/lint ve mypy PASS; OpenAPI/TypeScript kontratı,
split/manifest/sızıntı ve filtre kanıt matrisi dosya kontrolü PASS. Frontend
`pnpm check`: format/lint/typecheck ve 21 paket/93 test PASS. Son eşik
güçlendirmesinden sonra W8 ve yeni regresyon dosyaları ayrıca 24/24 PASS.
S01 regresyonu fiyat 72/72, NOT 19/19, OR 13/13; yanlış pozitif fiyat/NOT=0.

Değiştirilmeyen legacy golden set hâlâ kapısını geçiyor: fiyat F1=0.9847,
NOT exact=1, genel F1=0.9815. Ancak özellik F1=0.5806: bu set kategori içine
gömülü açık özellikleri çoğunlukla ayrıca etiketlemiyor. Bu uyuşmazlık gizlenmedi
ve golden etiketler parser çıktısına göre yeniden yazılmadı. Golden'a aynı
semantik inceleme, önceki sürüm koruma ve gerekçe kaydı ayrıca gerekir.

Model çıkarımı, bazı kategori/cinsiyet etiket tutarsızlıkları, karmaşık NOT ve
öz-düzeltme kapsamı hâlâ açık. 625 ve 72 sorguluk kümeler geliştirme/regresyon
verisidir. Gerçek ses/provider kabulü `VERIFY_REQUIRED`; ürün yayını `BLOCKED`.
Sonraki NLP işi: kalan NOT ve öz-düzeltme örneklerini ayrı semantik incelemek;
nihai kabul için geliştirmede görülmemiş veriyi ayrıca toplamak ve etiketlemek.
