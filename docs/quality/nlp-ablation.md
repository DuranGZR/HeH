# W10 / D49 — ONNX eşdeğerliği ve M0/M1/M2/M3 karşılaştırması

29.11.2026. D49 export ve ölçüm işi tamamlandı. FP32 ve FP16 yerel runtime
kapısını geçti; INT8 geçemedi. Bu sonuç bir üretim/model geçiş kararı değildir;
D50'de kalite, maliyet ve etkin ürün davranışı birlikte değerlendirilecek.

Makinece okunabilir kanıt: [ablation](w10-d49-onnx.json),
[export manifesti](w10-d49-export.json). Ağırlıklar ve ayrıntılı logit kayıtları
yalnız Git dışındaki `ml/artifacts/` altındadır. Manifest; kaynak checkpoint,
tokenizer, üç ONNX dosyası, export kodu ve paket sürümlerinin hash/kimliğini taşır.

## Yöntem ve kapsam

- AMD Ryzen 5 5600H, Windows, Python 3.12.16; CPUExecutionProvider,
  intra-op 2 / inter-op 1 thread, batch 1. GPU inference kullanılmadı.
- W9 DistilBERTurk checkpoint SHA256:
  `92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69`.
  Aynı checkpoint ve tokenizer ile PyTorch/FP32/INT8/FP16 ayrı süreçlerde çalıştı.
- 437/94/94 üyeliği korunmuş 625 geliştirme kaydı; her kayıt için ham metin ve
  API AST'sinin tam `normalized_query` metni olmak üzere 1.250 inference.
  Virgül/apostrof/Unicode konumları değiştirilmedi; kırpma yapılmadı.
- Eşdeğerlik, gold doğruluğu değildir: aynı sorguda alan/başlangıç/bitiş span
  kümesi, kategori ve OOD kararı PyTorch'a karşı ölçüldü. Her görünümde her
  kararın en az %99,5 eşleşmesi ve CPU p95 <= 50 ms istendi.
- Latency: dev'in sıralı ilk 60 kaydı, 5 ısınma; tokenizer + model + decoder.
  Süreler model yüklendikten sonradır. Tek yerel koşum; yük altında servis SLA'sı,
  mobil cihaz veya bağımsız ürün kabulü değildir.
- W9 tahminleriyle D49 PyTorch çıktısı kategori/OOD/span/invalid-BIO bazında
  625/625 birebir eşleşti. Ortak BIO decoder taşınırken davranış korundu.

## Eşdeğerlik

| Runtime | Ham span | Normalize span | Ham kategori / OOD | Normalize kategori / OOD | Karar |
| --- | ---: | ---: | ---: | ---: | --- |
| FP32 | 625/625 | 625/625 | 625/625 / 625/625 | 625/625 / 625/625 | PASS |
| INT8 | 610/625 (%97,60) | 591/625 (%94,56) | 625/625 / 624/625 | 624/625 / 624/625 | FAIL |
| FP16 | 625/625 | 625/625 | 625/625 / 625/625 | 625/625 / 625/625 | PASS |

FP32/FP16 karar eşleşmesi, logit veya kalibre güven skorlarının birebir eşitliği
anlamına gelmez. Maksimum logit farkları ve değişen INT8 kayıt ID'leri JSON'dadır.
INT8 hızına rağmen uygun runtime adayı değildir; test etiketlerine bakarak
quantizer ayarı değiştirilip bu ölçüm başarıya çevrilmedi.

## Yerel CPU ve RAM

MB = 1.000.000 byte. RSS tüm süreç çalışma kümesidir; model dosya boyutu veya
benzersiz fiziksel bellek değildir. Örneklenen tepe her inference sonrası alınır;
Windows OS tepe çalışma kümesi ayrıca gösterilir ve yükleme geçişlerini de kapsar.

| Runtime | Dosya MB | Yükleme sonrası RSS MB | Örneklenen tepe RSS MB | OS tepe MB | Yükleme sn | Ham p95 ms | Normalize p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PyTorch FP32 | 270,13 | 881,17 | 918,59 | 1.149,09 | 9,18 | 51,67 | 53,05 |
| ONNX FP32 | 270,24 | 346,37 | 367,08 | 443,11 | 0,80 | 17,30 | 16,76 |
| ONNX INT8 | 143,05 | 223,85 | 244,60 | 318,09 | 0,48 | 12,96 | 8,12 |
| ONNX FP16 | 135,22 | 479,20 | 498,66 | 499,56 | 0,81 | 16,64 | 16,47 |

Başlangıç süreleri ortak Python importlarını kapsamaz; runtime kurulumunu kapsar.
CPU'da FP16 dosyası küçük olsa da RSS FP32'den yüksektir; küçük dosyadan düşük
RAM sonucu çıkarılamaz. ORT süreçlerinde Torch/Transformers import edilmedi.

## Ablation: kalite ve toplam akış maliyeti

Aşağıdaki kalite değerleri geliştirmede görülmüş 94 kayıtlık `test` split'indendir;
bağımsız test değildir. Train/dev ve sınıf/alan ayrıntıları JSON'dadır.
M0 sınırlı ürün router'ı kullanır; 22 sınıflı araştırma kategori başarımı ürünün
tüm mantık ağacı doğruluğu değildir. M1'in slot başlığı yoktur. Ham strict span ile
normalize aday yüzeyi ayrı metriklerdir; birbirinin yerine karşılaştırılmaz.

| Varyant | Kategori macro F1 | OOD macro F1 | Ham strict slot F1 | Aday yüzeyi F1 |
| --- | ---: | ---: | ---: | ---: |
| M0 kurallar | 0,239510 | 1,000000 | — | 0,889241 |
| M1 TF-IDF | 0,967047 | 0,777427 | — | — |
| M2 PyTorch | 0,976157 | 1,000000 | 0,947205 | 0,946875 |
| M2 ONNX FP32 | 0,976157 | 1,000000 | 0,947205 | 0,946875 |
| M2 ONNX INT8 | 0,976157 | 0,941651 | 0,940994 | 0,940625 |
| M2 ONNX FP16 | 0,976157 | 1,000000 | 0,947205 | 0,946875 |
| M3 etkin kurallar, tüm runtime'lar | 0,239510 | 1,000000 | — | 0,889241 |

M3'te D48 politikası korunur: kalibrasyon kapalı, alan eşikleri null, semantik
tamamlama kapalı; model yalnız inceleme adayı üretir. Üç runtime'da da 625/625
etkin kural grafiği M0 ile aynıdır. Bu nedenle M3 kalite satırı M0'ın aynısıdır;
inceleme mention'larını etkin predicate sayarak bir uplift iddiası üretilmedi.

| Akış | p50 ms | p95 ms | ML RSS MB / backend RSS MB | Çekimser / inceleme |
| --- | ---: | ---: | ---: | ---: |
| M0 | 2,47 | 6,14 | ölçülmedi | — |
| M1 üç başlık | 0,78 | 0,85 | 137,32 / — | — |
| M3 FP32 | 18,69 | 22,72 | 345,36 / 73,67 | 1.750 / 245 |
| M3 INT8 | 12,50 | 15,73 | 220,96 / 73,49 | 1.752 / 238 |
| M3 FP16 | 20,33 | 24,19 | 477,43 / 73,58 | 1.750 / 245 |

M3 süreleri iki kural geçişi, yerel worker IPC, tokenizer, ORT, graf birleştirme
ve inceleme politikasını kapsar; provider/ağ yoktur. M1 RSS tek süreç örneğidir;
M3 bellek değerleri replay sonu örneğidir, tepe değildir. İki süreç RSS'i ortak
sayfalar nedeniyle benzersiz fiziksel toplam olarak toplanmaz. M0 için ayrı RSS
ölçülmedi; ONNX model RAM karşılaştırması üstteki izole süreç tablosundadır.
Herhangi bir ML mention'ı otomatik fiyat/NOT/OR/provider filtresine dönüşmedi.

## Uygulama ve doğrulama

- ONNX opset 17, dinamik batch/sequence, açık attention mask; PyTorch 2.8'in
  legacy export yolu sabitlenmiştir. Native ONNX shape inference kullanılır;
  bu grafikte çözülemeyen ORT symbolic inference kapatılmıştır.
- INT8: dynamic, MatMul constant-B, per-channel QInt8. FP16: IO FP32 kalır,
  converter'ın varsayılan desteklenmeyen op listesi korunur. Converter dikkat
  maskesini `-3.4e38` yerine `-10000` sınırına, çok küçük sabitleri sınır değerine
  yuvarlar; parity bunun ardından ölçülmüştür.
- Windows child-process codepage farkı aday yüzeyi doğrulamasında yakalandı;
  JSON IPC ASCII escape kullanır. Türkçe, apostrof ve emoji subprocess testi var.
- Offline tiny DistilBERT testleri gerçek üç grafiği export eder; farklı batch,
  padding ve 128 token, limit aşımı, bozuk hash/yol ve checkpoint uyumsuzluğu
  doğrulanır. Testler pretrained ağırlık indirmez.
- Backend: 232 test PASS, 4 PostgreSQL integration testi seçilmedi; Ruff,
  format, mypy ve OpenAPI/TypeScript sözleşme eşliği PASS. ML: 53 test PASS;
  Ruff/format PASS. Split hash/üyelik/sızıntı kontrolleri PASS.
- D43/D46–D48 kaynak hash'lerinin işaret ettiği değişiklik öncesi
  `predict.py`, `metrics.py`, `data_collator.py` kopyaları
  [kaynak arşivinde](../archive/w10-pre-d49-code/sha256.json) korundu.

Frontend, fiziksel cihaz, gerçek ASR, PostgreSQL ve uzak CI bu adımda yeniden
çalıştırılmadı. Ürün kabulü `VERIFY_REQUIRED`; API hâlâ M0. D50 seçim ADR'si ve
W10 hafta sonu kapısı açık; bu rapor tek başına haftayı/yayını tamamlamaz.

Resmî yöntem kaynakları:
[ORT quantization](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html),
[ORT float16](https://onnxruntime.ai/docs/performance/model-optimizations/float16.html).
