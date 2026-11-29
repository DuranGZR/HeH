# HEH W9 DistilBERTurk model kartı

Durum: TRAINED_OFFLINE_ONLY. API'ye veya mağazaya dağıtılmadı; ağırlıklar Git dışında.
Kaynak: [dbmdz/distilbert-base-turkish-cased](https://huggingface.co/dbmdz/distilbert-base-turkish-cased); kaynak lisansı MIT.
Sabit revision: `8ecd4d034c2612d4c5940795b4f2552a9f3543d6`.

Görev: Türkçe ürün sorgusunda sekiz alanın ham karakter span adayları, 22 kategori
ve OOD. Fiyat, NOT/OR, polarity, canonical değer veya provider filtresi üretmez.
Veri 625 geliştirme sorgusu: 437 train / 94 dev / 94 test; sentetik/simüle ASR.
Bağımsız veya gerçek cihaz kabulü değildir. Sorgular/üyelikler değiştirilmedi.

Tam encoder, seed 42, 10 epoch, batch 8, accumulation 2, LR 5e-5; dev ortalama
slot/kategori/OOD F1 ile 9. epoch seçildi. Test seçimden sonra ölçüldü.
Eğitim donanımı RTX 3050 Ti 4 GiB, BF16, Torch 2.8.0+cu128.

Test strict slot F1: 0.9472; kategori macro F1:
0.9762; OOD macro F1: 1.0000.
OOD pozitif test desteği sadece 5; model-adı span F1 0.6250
ve desteği 8 olduğu için sınırlıdır. Yanlış adaylar ve kategori/cinsiyet etiket
farkları sürer. Confidence kalibre edilmedi; API'de güvenli filtre sayılmaz.

Checkpoint SHA-256: `92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69`.
Boyut 257.62 MiB. Safetensors yeniden yükleme tahmin parity'si PASS.
İki CPU thread, FP32, tokenizer dahil, 5 warmup/30 sorgu: p95
51.63 ms; ağ/API/telefon ölçümü değildir.

[Tam deney](../../docs/quality/w9-distilberturk.json) · [Karşılaştırma ve sınırlar](../../docs/quality/nlp-w9-gate.md).
