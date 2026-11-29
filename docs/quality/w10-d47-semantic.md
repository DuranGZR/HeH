# W10 / D47 — semantik özellik eşleme deneyi

29.11.2026: D47 deney/yazılım ve veri bütünlüğü kabulü PASS. Semantik otomatik
tamamlama için yeterince güvenli dev eşiği bulunamadı; özellik **KAPALI** kaldı.
Bu sonuç, modelin API'ye alınması veya W10 haftasının tamamlanması değildir.

## Kavram ve model sözleşmesi

`data/ontology/attributes.v1.yaml` mevcut sözlüğün 31 attribute/material kavramını,
etiketini ve alias'larını değiştirmeden tanımlar. Açıklamalar ürün kavramlarını
anlatır; provider facet ID'si, URL parametresi veya filtre doğrulaması içermez.
`provider_filters=false` zorunludur. Suya dayanıklı/su geçirmez ifadelerinin mevcut
sözlükte aynı kavramda toplanması bir sertifika veya tam su geçirmezlik kanıtı değildir.
Kavramın anılması, olumlu istek veya mağazanın filtreleyebilmesi anlamına gelmez.
NOT/OR/fiyat ve gerçek provider kabiliyeti bu deneyden türetilmez.

Model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, Apache-2.0,
revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`. Ayrı semantic registry,
mevcut iki transformer deneyinin registry/karşılaştırma sözleşmesini değiştirmez.
117.653.760 parametre; çıktı 384 boyut. Resmî model kartındaki attention-mask
mean pooling kullanıldı, vektörler cosine için birim norma getirildi. Encoder
frozen, CPU FP32 / iki thread; fine-tuning yapılmadı. Remote code kapalı ve
safetensors zorunlu. Tanımlar 128 token sınırıyla kodlandı; taşma kesilmez, hata verir.
Yeni servis veya sentence-transformers bağımlılığı eklenmedi. Mevcut Transformers/
Torch kullanıldı; zaten kurulu PyYAML, YAML kataloğu için doğrudan ML bağımlılığı yapıldı.

## Veri, kapsam ve etiketler

625 geliştirme sorgusunun **gold span'ları verilerek** 2.679 metin parçası çıkarıldı.
Attribute/material span'ları kendi insan etiketli canonical kavramına; diğer
alanlar bu aşama için null hedefe sahiptir. Bu bir gold-span-conditioned eşleme
deneyidir; alan tespiti veya uçtan uca arama doğruluğu değildir. 437/94/94 sorgu
üyeliği, ana anotasyonlar ve hash kilitleri değişmedi.

Model skorlarını görmeden 52 elle yazılmış geliştirme örneği kaydedildi: dev/test
26'şar. Paraphrase, yakın fakat farklı anlam, sayısal/ürün adı ve negated mention
örnekleri içerir. Test kavramları dev paraphrase kavramlarından farklı seçildi;
bu veri yine sentetik geliştirme verisidir, bağımsız ürün kabulü değildir.

Ön incelemede `su geçiren kumaş` örneğinin null hedefi düzeltildi: cümlede kumaş
malzemesi açıkça vardır; su geçirmezlik çıkarılamaz. Önceki 52 satır archive'da,
gerekçe [inceleme kaydında](d47-challenge-label-review.json) korundu. Bu düzeltmede
model veya parser çıktısı kullanılmadı; diğer sorgu/etiketler yeniden yazılmadı.

Toplam 2.731 satır ve 792 farklı metin, 31 sabit kavram tanımıyla karşılaştırıldı.
Pozitif destek train/dev/test: 170 / 49 / 63. Negatif, corpus/challenge ve
olumsuz anılan kavram dilimleri JSON'da ayrı raporlanır. Polarity yalnız kaynak
etiketidir; embedding'in tahmin ettiği bir kutup gibi sunulmaz.

## Recall ve güvenli eşik kararı

İlk aşama baseline'ı mevcut alias'ların kelime sınırıyla aranmasıdır; bu yardımcı
baseline tam M0 parser değildir. Birden fazla alias'da en uzun eşleşme kullanılır.
Semantik aday sadece alias bulunamayan parçalar için incelenir. Sözlük kararını
modelle değiştiren bir yol eklenmedi.

| Dilim | Pozitif destek | Recall@1 | Recall@3 | Recall@5 |
| --- | ---: | ---: | ---: | ---: |
| Dev corpus gold span | 34 | 0.6471 | 0.8235 | 0.8235 |
| Test corpus gold span | 49 | 0.7551 | 0.8163 | 0.8163 |
| Dev alias kaçırdığı pozitif | 12 | 0.6667 | 0.8333 | 0.9167 |
| Test alias kaçırdığı pozitif | 10 | 1.0000 | 1.0000 | 1.0000 |

Son satır sadece 10 geliştirme örneğidir; genel doğruluk iddiası değildir. Listeye
doğru kavramı almak, hangi adayın gerçekten istendiğini güvenli ayırt etmek değildir.

Eşik politikası ölçüm öncesi sabitlendi: yalnız dev alias-miss diliminde precision
en az 0.95, negatif false-match oranı en fazla 0.05 ve en az 5 kabul. Koşulu
sağlayanlar içinde recall en yüksek, eşitlikte düşük cutoff seçilir. Test verisi
eşik seçmez; uygun eşik yoksa tamamlamayı kapatan sentinel kullanılır.

| Dev cosine cutoff | Kabul | Doğru | Yanlış | Precision |
| --- | ---: | ---: | ---: | ---: |
| 0.50 | 46 | 8 | 38 | 0.1739 |
| 0.60 | 30 | 7 | 23 | 0.2333 |
| 0.70 | 20 | 6 | 14 | 0.3000 |
| 0.80 | 5 | 4 | 1 | 0.8000 |
| 0.90 | 0 | 0 | 0 | N/A |

390 dev alias-miss örneğinin yalnız 12'si pozitifti. Sabit tablonun yanı sıra
tüm gözlenen dev top-1 skorları eşik adayı olarak tarandı; kabul koşulu sağlanmadı.
Örneğin `ekranı sabit duran monitör`, `pivot` için cosine 0.8029 alıyor. Benzerlik
skoru doğru/istenen özellik yüzdesi değildir; karşıt anlamlar yakın düşebiliyor.

Seçim `enabled=false`, `cutoff=1.000001`: bu cosine üst sınırını aşan değer bir
güven eşiği değil **devre dışı bırakma sentinel'idir**. Kabul edilmiş semantik
aday sayısı sıfır; precision N/A. Sıfır yanlış kabul, modelin kusursuz olması
değil, semantik yolun çekimser kalmasıdır. Alias-first sonuçları bu nedenle
alias baseline'ıyla aynıdır; onun bağlam/etiket farkları da raporda korunur.

## Maliyet ve tekrar üretim

Catalog embedding'leri önceden oluşturuldu. Tek span encode + 31 kavram üzerinde
cosine top-k: CPU FP32 / iki thread, 5 warmup / 60 dev parçası; query cache yok.
Doğrulanan koşuda p50 26.93 ms, p95 31.95 ms; aynı kodla tekrarda p95 36.43 ms.
Bu kısa span benchmark'ıdır; tam sorgu, API, telefon veya ONNX ölçümü değildir.
Örneklenen RSS yaklaşık 942 MiB; OS peak veya modele özel ek RAM değildir.
İlk yükleme ve catalog hazırlama süreleri JSON'da ayrıca tutulur.

İki çevrimdışı koşuda catalog/query embedding dosyalarının, tahminlerin ve model
varlıklarının hash'leri; seçilen cutoff, dilim metrikleri ve dev eşik tablosu
birebir eşleşti. Kaynak ağırlık/config/tokenizer, corpus manifest, catalog,
challenge, registry, uv.lock ve ilgili kod hash'leri kaydedildi. Embedding'ler ve
ağırlıklar Git dışında `ml/artifacts/d47-*` ve model cache'inde kalır.

[Tam JSON kanıtı](w10-d47-semantic.json) ve [ML kullanım komutları](../../ml/README.md).

## Kontroller ve sıradaki iş

- ML kilitli kurulum, Ruff format/lint ve **44 test PASS**; testler ağsız yerel
  rastgele encoder kullanır, pretrained model indirmez.
- Pooling/padding, finite/unit vector, top-k tie sırası, recall/FPR paydaları,
  güvenli eşik bulunamayınca kapatma, kaynağı koruma ve tam deney tekrarı test edildi.
- Split/veri bütünlüğü PASS; ana 625 sorgu ve 437/94/94 üyelikler değişmedi.
- Backend/frontend çalışma zamanı değiştirilmedi; bu adımda tüm backend/frontend,
  uzak CI, PostgreSQL veya gerçek cihaz testleri tekrarlanmadı. API rules-only kalır.

D47 ölçüm kapsamı tamamlandı; bu embedding adayı güvenli otomatik tamamlamaya
uygun kabul edilmedi. Sıradaki iş **D48 güven kalibrasyonu ve çekimserlik**.
D49 ONNX/ablation ve D50 toplam model/runtime kararı açık kalır.

Kaynak: [resmî multilingual MiniLM model kartı ve pooling örneği](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2).
