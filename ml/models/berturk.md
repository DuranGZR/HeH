# HEH W9 BERTurk model kartı

Durum: TRAINED_OFFLINE_ONLY. API'ye veya mağazaya dağıtılmadı; ağırlıklar Git dışında.
Kaynak: [dbmdz/bert-base-turkish-cased](https://huggingface.co/dbmdz/bert-base-turkish-cased); kaynak lisansı MIT.
Sabit revision: `b6e1de16c983e0f2c70664591ea3f22810072608`.

Görev: Türkçe ürün sorgusunda sekiz alanın ham karakter span adayları, 22 kategori
ve OOD. Fiyat, NOT/OR, polarity, canonical değer veya provider filtresi üretmez.
Veri 625 geliştirme sorgusu: 437 train / 94 dev / 94 test; sentetik/simüle ASR.
Bağımsız veya gerçek cihaz kabulü değildir. Sorgular/üyelikler değiştirilmedi.

Tam encoder, seed 42, 10 epoch, batch 8, accumulation 2, LR 5e-5; dev ortalama
slot/kategori/OOD F1 ile 8. epoch seçildi. Test seçimden sonra ölçüldü.
Eğitim donanımı RTX 3050 Ti 4 GiB, BF16, Torch 2.8.0+cu128.

Test strict slot F1: 0.9598; kategori macro F1:
0.9943; OOD macro F1: 1.0000.
OOD pozitif test desteği sadece 5; model-adı span F1 0.6667
ve desteği 8 olduğu için sınırlıdır. Yanlış adaylar ve kategori/cinsiyet etiket
farkları sürer. Confidence kalibre edilmedi; API'de güvenli filtre sayılmaz.

Checkpoint SHA-256: `71b3e2de93bd834c30bb50ead596826f2c93e41f36e18b7c626e27037ba57427`.
Boyut 422.12 MiB. Safetensors yeniden yükleme tahmin parity'si PASS.
İki CPU thread, FP32, tokenizer dahil, 5 warmup/30 sorgu: p95
102.80 ms; ağ/API/telefon ölçümü değildir.

[Tam deney](../../docs/quality/w9-berturk.json) · [Karşılaştırma ve sınırlar](../../docs/quality/nlp-w9-gate.md).
