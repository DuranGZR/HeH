# HEH DistilBERTurk ONNX FP32 model kartı

Güncelleme: 30.11.2026, W11/D54. Sahip/bakım: HEH deposu. Durum: **inceleme/shadow
adayı**; aktif ürün kriterlerini M0 üretir. ML rollout ve bağımsız ürün kabulü yoktur.

## Artifact ve görev

| Kimlik | Sabit değer |
| --- | --- |
| Serving sürümü | `distil-d49-fp32` |
| Kaynak encoder | `dbmdz/distilbert-base-turkish-cased` |
| Kaynak revision | `8ecd4d034c2612d4c5940795b4f2552a9f3543d6` |
| Eğitilmiş checkpoint SHA256 | `92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69` |
| FP32 ONNX SHA256 | `85504ad5df13395beb89d998112294e17487e161e183269d3e2ae9710dd2da4e` |
| Tokenizer SHA256 | `4c1412c5c3ba29c3a9a306431c0768203060f93f20317c16218b1d23443c6cd4` |
| Serving manifest SHA256 | `095e1fcf54d36513d7f4298ffaabeffb7927e829f9b703d4ff8874dec76d7b33` |

Türkçe ticaret sorgularından kategori/brand/color/size/gender/material/attribute/model
mention'ları için 17 BIO etiketi, 22 kategori ve iki OOD sınıfı üretir. Maksimum
128 token; truncation yapılmaz. Input `input_ids`/`attention_mask` int64,
output `slots`/`category`/`ood` float32. Dosya 270.236.548 byte, opset 17.
Serving yalnız CPU ORT 1.23.2 + tokenizers/NumPy kullanır; API Torch/Transformers
yüklemez. Çalışan sürümler `backend/uv.lock` ile kilitlidir.

Model mention'ları fiyat/sayı sınırı, NOT/OR, polarity, canonical değer veya
provider filtre ID'si belirlemez. Bu işler M0 ve doğrulanmış provider çözümündedir.
Kategori/OOD başlıkları aktif ürün yönlendirmesine devredilmedi. `onnx_model_version`
yalnız başarılı model çalışmasını bildirir; çıktı yetkisi değildir.

## Eğitim ve veri

[Veri kartı](dataset-card.md): 625 geliştirme sorgusu, grup split'i 437/94/94,
seed 42. W9 eğitim bütçesi 10 epoch, batch 8, accumulation 2, LR 5e-5,
weight decay 0,01, max length 128. Dev strict slot F1/kategori macro F1/OOD macro
F1 eşit ortalamasıyla epoch 9 seçildi; eşitlikte ilk epoch tercih edilir.
Tam Distil tekrarı checkpoint/eğri/tahminde aynı sonucu verdi.
[Kaynak deney](../quality/w9-distilberturk.json), [W9 gate](../quality/nlp-w9-gate.md).
Serving sırasında eğitim, online öğrenme veya kullanıcı sorgusu toplama yoktur.

## Ölçümler ve sınırlar

W9 geliştirme test split'i (94 sorgu): strict slot F1 **0,947205**, kategori macro
F1 **0,976157**, OOD macro F1 **1,0**; OOD desteği yalnız **5** sorgudur. Model alanı
slot F1'i **0,625**, attribute F1'i **0,886076**; küçük destekler genellenebilir
kalite kanıtı değildir. 625 sorgunun tamamı geliştirmede görüldü; split hash'i sabit
olsa da bunlar nihai bağımsız kabul değildir.

FP32 export, 625 ham ve 625 normalize girdide PyTorch kararlarıyla %100 span/
kategori/OOD eşliği verdi. [D49](../quality/nlp-ablation.md). INT8 parity kapısını
geçmedi; FP16 daha yüksek CPU RAM nedeniyle seçilmedi. D47 güvenli semantik cutoff
ve D48 kalibrasyon kabul edilmedi; eşikler null ve otomatik tamamlama kapalıdır.
Ham confidence kalibre edilmiş olasılık olarak gösterilemez.

D53 yerel Windows CPU TCP HTTP p95 **29,18ms**, sekiz istemcili burst **55,31ms**;
625/625 M0 intent'i korundu. [D53 kanıtı](../quality/w11-d53-shadow.json).
Bunlar kalite artışı veya WAN/TLS/Linux production kapasitesi kanıtı değildir.
Gerçek ASR/cihaz/provider kabulü açık; dil/aksan/demografik fairness analizi yapılmadı.

## Dağıtım, güvenlik ve lisans

Model varsayılan kapalıdır (`HEH_NLP_MODE=rules`). Shadow opt-in, mutlak read-only
bundle yolu ve sabit hash doğrulaması ister. Prewarm ayrı process'te yapılır;
120ms timeout, worker busy veya hata durumunda M0 korunur. Timeout/error process'i
kapatır ve otomatik restart yapmaz. [İzleme](monitoring.md), [rollback](../runbooks/nlp-rollback.md).

Kaynak encoder lisansı yerel [registry](../../ml/models/registry.json) kaydında
29.11.2026 itibarıyla MIT olarak kayıtlıdır. Bu kayıt eğitim verisinin kullanım
hakkı veya dağıtım onayı değildir. Dağıtım öncesi source model/tokenizer lisans ve
notice dosyalarının artifact paketinde korunması ayrıca doğrulanmalıdır; bu adımda
ağırlık yayınlanmadı. Artifact'lar Git'e/imaja eklenmez; hash değişikliği otomatik
kabul edilmez. Yeni model için offline deney, provenance, parity ve D55 gate gerekir.
