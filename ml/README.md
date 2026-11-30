# HEH — W9–W10 çevrimdışı ML deneyleri

Bu ortam API'den ayrıdır. Python 3.12 ve `uv.lock` ile kurulur:

29.11 genel denetimiyle güncel ortam Transformers `5.24.1`, ONNX `1.22.0` ve
pytest `9.2.0` kullanır. W9/W10 eğitim ve D49 ölçüm raporları kendi kayıtlı eski
paket sürümlerinin tarihsel kanıtıdır; yeniden yazılmadı. Aynı gerçek checkpoint
yeni Transformers ile 625 ham + 625 normalize sorguda span/kategori/OOD kararlarını
%100 korudu: [parity kanıtı](../docs/quality/repository-audit-model-parity.json).
Bu, yeni ortamda tam GPU eğitim tekrarı veya bağımsız ürün kabulü değildir.

```powershell
cd ml
uv sync --frozen --extra training --extra export --dev --python 3.12
uv run --extra training --extra export pytest -q
uv run --extra training --extra export ruff format --check .
uv run --extra training --extra export ruff check .
uv run --extra training python -m heh_nlp.train_linear --output artifacts/m1-yeni-deney
```

M1 karakter 3–5 gram TF-IDF + dengeli LogisticRegression ile kategori, niyet
ve OOD sınıflandırır. Fiyat, NOT/OR veya provider filtresi üretmez. TF-IDF ve
sınıflandırıcılar yalnız 437 eğitim kaydına fit edilir; dev/test yalnız ölçülür.
Mevcut 94 dev ve 94 test kaydı geliştirmede görülmüştür. Buradaki test adı
bağımsız nihai kabul anlamına gelmez; model seçimi için nihai başarı iddiası yoktur.

Önce backend'de `uv run python -m scripts.nlp.split_by_group --check` çalışmalıdır.
Eğitim yükleyicisi kaynak hash'lerini, ID/şablon gruplarını ve üyelik kilidini
kontrol eder. Kilit, etiket düzeltmelerinin kayıtları başka split'e taşımasını engeller.

Her deney yeni bir çıktı dizini ister. Metrics JSON; seed, kaynak hash'leri,
Git SHA/dirty durumu, eğitim kodu ve bağımlılık kilidi hash'leri, paket sürümleri,
train/dev/test sınıf raporları, hatalı ID'ler ve süreleri içerir. RAM değeri yalnız
Python tracemalloc kapsamıdır; toplam süreç RAM'i değildir. Tek seed kararlılık
kanıtı değildir; inference süresi yerel CPU ölçümüdür.

`artifacts/` Git dışıdır. Pickle yalnız kendi ürettiğimiz güvenilir deney dosyasıdır;
harici pickle açılmaz ve API'ye yüklenmez. Güncel M1 henüz production adayı değildir.

DistilBERTurk ve BERTurk kaynakları/revision/lisans bilgisi `models/registry.json`
dosyasında kaydedildi. İkisi de D44 kapsamında gerçek GPU fine-tuning'den geçti;
D45 [karşılaştırması ve sınırlar](../docs/quality/nlp-w9-gate.md) kaydedildi.
Windows training ek bağımlılığı Torch 2.8.0 CUDA 12.8, Linux CI aynı sürümün CPU
wheel'ini kullanır. Global Python değiştirilmez. 4 GiB RTX 3050 Ti'de CUDA ve
BF16 doğrulandı; dev üzerinden seçilen checkpoint'lerin safetensors yüklemesi test edildi.

```powershell
uv run --extra training python -m heh_nlp.train --config heh_nlp/configs/distilberturk.toml --output artifacts/distil-yeni --device cuda
uv run --extra training python -m heh_nlp.train --config heh_nlp/configs/berturk.toml --output artifacts/bert-yeni --device cuda
```

İki deney aynı seed=42, 10 epoch, batch=8, accumulation=2 ve LR=5e-5 bütçesini
kullanır. Tam encoder güncellenir; 17 BIO slot, 22 kategori ve iki OOD sınıfı için
üç başlık vardır. Kategori/OOD karekök ters frekans ağırlıkları yalnız train'den
hesaplanır. Kayıp üç cross-entropy'nin toplamıdır. Gradient normu 1.0 ile sınırlanır.
BF16 desteklenmezse FP16+GradScaler kullanılır ve atlanan güncellemeler kaydedilir;
CPU'da FP32 çalışır. CUDA istenip yoksa hata verilir, sessiz CPU geçişi yapılmaz.

Checkpoint seçimi yalnız dev strict slot F1, kategori macro F1 ve OOD macro F1
ortalamasıdır; eşitlikte ilk epoch korunur. Test sonuçları checkpoint seçildikten
sonra hesaplanır. Mevcut test daha önce geliştirmede görülmüştür; bu yöntem onu
bağımsız kabul setine dönüştürmez. DistilBERTurk tam eğitiminin aynı makinede iki
tekrarı checkpoint/eğri/tahmin bazında birebir eşleşti; farklı seed/hardware kanıtı değildir.

Backend'den M0 adayları dışa aktarılıp mevcut yerel M1 ile karşılaştırılır:

```powershell
# backend/ dizininde
uv run python -m scripts.nlp.export_w9_reference --output ../ml/artifacts/m0-yeni.json
# ml/ dizininde; yollar aynı deneylerin yerel çıktıları olmalı
uv run --extra training python -m heh_nlp.compare --m0 artifacts/m0-yeni.json --m1 artifacts/m1-yeni-deney --m2 artifacts/distil-yeni artifacts/bert-yeni --output artifacts/compare-yeni.json
```

Karşılaştırma korpus/checkpoint/tahmin hash'lerini ve her iki transformer'ın bütçe
tamamlanmasını kontrol eder. M1 pickle yalnız kendi yerel eğitim çıktımızdır.
M1 slot çıkarmaz; M0 normalize metin, M2 ham metin kullanır. Ortak slot metriği
field/surface aday kümesidir; canonical AST/fiyat/NOT/OR eşdeğerliği değildir.
Şimdiki API M0 kullanmaya devam eder. W10/D46 aday grafiği ve D47 semantik deney
tamamlandı; sıradaki iş D48 kalibrasyondur. D49 ONNX/ablation kabulü açık kalır.

D46 kural kilitli aday grafiği [uygulandı ve ölçüldü](../docs/quality/w10-d46-hybrid.md).
Ham eğitim sorgularının offset'leri normalize AST'ye kopyalanmaz. Çevrimdışı köprü:

```powershell
# backend/ dizininde
uv run python -m scripts.nlp.d46_hybrid export --output ../ml/artifacts/d46-yeni-inputs.json
# ml/ dizininde; kendi kayıtlı W9 experiment dizininizi kullanın
uv run --extra training python -m heh_nlp.predict --experiment artifacts/m2-distil-w9-repeat --inputs artifacts/d46-yeni-inputs.json --output artifacts/d46-yeni-candidates.json
# backend/ dizininde
uv run python -m scripts.nlp.d46_hybrid evaluate --predictions ../ml/artifacts/d46-yeni-candidates.json --output ../ml/artifacts/d46-yeni-audit.json
```

`predict` yalnız yereldeki kayıtlı safetensors checkpoint'i yükler; hash, revision
ve etiket uzayını kontrol eder. Tokenizer/config cache'i yoksa offline hata verir.
Mention skoru seçilen ilk wordpiece olasılıklarının minimumudur; kalibre edilmiş
doğruluk yüzdesi değildir. Orphan-I sayısı sorguya eklenir; bu sorgunun adayları
grafik birleştirmede karantinada kalır. Bu komutlar API'yi hybrid moda geçirmez.

D47 [semantik aday eşleme deneyi](../docs/quality/w10-d47-semantic.md), mevcut
Transformers ile 31 kavram üzerinde multilingual MiniLM mean pooling + cosine
top-k kullanır. Modelin sabit commit'i/lisansı `models/semantic-registry.json`;
provider bilgisi taşımayan kavramlar `data/ontology/attributes.v1.yaml` içindedir.

```powershell
uv run --extra training python -m heh_nlp.eval_semantic --output artifacts/d47-yeni
# Model cache'i hazır olduktan sonra çevrimdışı tekrar
uv run --extra training python -m heh_nlp.eval_semantic --output artifacts/d47-tekrar --offline
```

Gold attribute/material span'ı verilerek kavram eşleme ölçülür; diğer alanlar
null hedefli dikkat dağıtıcı örneklerdir. 52 elle yazılmış challenge örneği ayrı
raporlanır. 625 sorgunun split/etiketleri değiştirilmez. Bu, uçtan uca tespit veya
bağımsız kabul deneyi değildir. Eşik yalnız dev'de alias bulunamayan örneklerden
seçilir; test ayar seçmez. Precision/FPR/destek koşulu sağlanamadığından mevcut
sonuç `enabled=false` kaldı. Cosine skorundan kutup, provider filtresi veya UI
güven yüzdesi çıkarılmaz. Tam metrikler, eşik tablosu, hatalı aday ID'leri ve
embedding/model/kaynak hash'leri her yeni deney dizininde saklanır.

D48 [güven/çekimserlik politikası](../docs/nlp/confidence-policy.md) ve
[ölçüm raporu](../docs/quality/w10-d48-calibration.md) uygulanmıştır:

```powershell
# backend/ dizininde; D46'nın kayıtlı checkpoint tahminleri
uv run python -m scripts.nlp.d48_confidence prepare --predictions ../ml/artifacts/d46-distil-candidates-final.json --output ../ml/artifacts/d48-yeni-labelled.json
# ml/ dizininde
uv run --extra training python -m heh_nlp.calibrate --dataset artifacts/d48-yeni-labelled.json --output artifacts/d48-yeni
# backend/ dizininde
uv run python -m scripts.nlp.d48_confidence replay --predictions ../ml/artifacts/d46-distil-candidates-final.json --policy ../ml/artifacts/d48-yeni/policy.json --output ../ml/artifacts/d48-yeni-replay.json
```

İnsan etiketli span'ın normalize konumu tekil ankrajla bulunamıyorsa skor etiketi
üretilmez. Dev fit/seçim template grupları ayrıdır; train/test fit veya eşik seçmez.
Ham min-wordpiece skoruna sigmoid fit edilir; test etiketlerini değiştirmenin
fit/policy'yi değiştirmediği test edilir. Onay için ayrı dev seçiminde ECE ve
Brier kötüleşmemelidir; yeni aday alan eşikleri ayrıca destek/Wilson kapısı ister.
Mevcut sigmoid bu kapıyı geçmedi: calibration_enabled=false, alan eşikleri null.
Backend politikası yalnız inceleme/çekimserlik durumu verir; skor yüzdesi veya
aktif filtre eklemez. D47 semantik tamamlama kapalı kalır; sırada D49 vardır.

D43 hazırlığı model ağırlığı veya Torch gerektirmez. `tokenizer` ek bağımlılığı
Transformers 4.57.6'yı, `uv.lock` geçişli bağımlılıkları sabitler. CI testleri yerel
WordPiece fixture'ı kullanır; test sırasında ağ erişimi hatadır. Gerçek tokenizer
hazırlığı ilk çalışmada yalnız registry'deki sabit commit'ten tokenizer dosyalarını indirir:

```powershell
uv run --extra tokenizer python -m heh_nlp.prepare_tokens --output artifacts/d43-yeni
uv run --extra tokenizer python -m heh_nlp.prepare_tokens --output artifacts/d43-tekrar --offline
```

Hazırlık, ham anotasyon metnindeki Unicode codepoint konumlarını kullanır;
metni normalize etmez. Sekiz alan için sabit 17 BIO etiketi vardır. Her tokenizer
kelimesinin ilk parçası etiketlenir; devam parçaları ve özel token'lar `-100` olur.
Fiyat ve birim span'ları doğrulanır ancak BIO hedefi değildir. NOT/OR ve polarity
bu aday çıkarımından türetilmez. Sınırı kelimeyi kesen, çakışan, kaybolan veya
128 token sınırını aşan kayıt açık hata üretir. Bir hata varsa hiçbir split veri
dosyası yazılmaz; hata raporu saklanır. Anotasyonlar otomatik düzeltilmez.

Her model dizinindeki `train/dev/test.jsonl` satırları `id` ve `features` içerir.
`features` yalnız tokenizer model girişleri ve `labels` içerir. İleride eğitimde
yalnız `features` modele verilir; dinamik padding için hazır
`transformers.DataCollatorForTokenClassification` kullanılır (`label_pad_token_id=-100`).
Sağ/sol padding NumPy ile gerçek collator üzerinde test edilir; PyTorch eğitimi
D44 kapsamındadır. Rapor; kaynak/üyelik doğrulamasını geçen korpusun manifest,
registry, kod, kilit, tokenizer ve çıktı hash'lerini, sürümleri ve hata ID'lerini kaydeder.

Kaynaklar: [scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html),
[Hugging Face token classification](https://huggingface.co/docs/transformers/tasks/token_classification),
[DistilBERTurk model kartı](https://huggingface.co/dbmdz/distilbert-base-turkish-cased).

## D49 ONNX export ve ölçüm

[Ölçüm ve ablation raporu](../docs/quality/nlp-ablation.md): FP32/FP16 karar
eşdeğerliği PASS; INT8 FAIL. API M0 kullanmaya devam eder. ONNX süreci yalnız
tokenizers/NumPy/ORT kullanır; Torch/Transformers eğitim/export ortamında kalır.
Bu CLI bir serving adapter değildir; D51 serving/fallback işi ayrıdır.
[D50 kararı](../docs/adr/0007-nlp-model-decision.md) W11 adayı olarak FP32'yi
seçer; kalibrasyon/semantik ve üretime ML geçişi onaylanmamıştır.

Aşağıdaki yollar mevcut yerel W9/D46 çıktıları içindir; yeni koşumlar yeni çıktı
adı ister. `d46-inputs-v2.json`, backend AST'sinin tam normalize sorgularını içerir.

```powershell
# ml/; W9 checkpoint ve D46 normalize girdi kanıtları önceden bulunmalı
uv run --extra training --extra export python -m heh_nlp.export_onnx --experiment artifacts/m2-distil-w9-repeat --output artifacts/d49-yeni-bundle
foreach ($engineName in @('torch', 'fp32', 'int8', 'fp16')) {
  uv run --extra training --extra export python -m heh_nlp.benchmark_onnx --bundle artifacts/d49-yeni-bundle --engine $engineName --experiment artifacts/m2-distil-w9-repeat --normalized artifacts/d46-inputs-v2.json --output "artifacts/d49-$engineName.json"
  if ($LASTEXITCODE -ne 0) { throw 'Runtime benchmark failed' }
}
uv run --extra training --extra export python -m heh_nlp.benchmark_linear --experiment artifacts/m1-w9-final --output artifacts/d49-yeni-m1.json
# backend/; M0 ve üç M3 replay'i, ML worker bu dizinden başlatılır
uv run python -m scripts.nlp.benchmark --mode rules --bundle ../ml/artifacts/d49-yeni-bundle --output ../ml/artifacts/d49-m0-pipeline.json
foreach ($engineName in @('fp32', 'int8', 'fp16')) {
  uv run python -m scripts.nlp.benchmark --mode hybrid --bundle ../ml/artifacts/d49-yeni-bundle --variant $engineName --output "../ml/artifacts/d49-m3-$engineName.json"
  if ($LASTEXITCODE -ne 0) { throw 'Pipeline benchmark failed' }
}
# ml/; directory içindeki d49-*.json dosyalarını birleştirir
uv run --extra training --extra export python -m heh_nlp.onnx_ablation --bundle artifacts/d49-yeni-bundle --directory artifacts --m0 artifacts/m0-w9-reference-v2.json --m1 artifacts/d49-yeni-m1.json --output artifacts/d49-yeni-ablation.json
```

Mevcut `d49-*.json` dosyaları varsa üzerlerine yazılmaz. Tekrarda ayrı bir
benchmark dizini kullanıp tüm `--output` yollarını ve `--directory` değerini ona
yöneltin; dosya adlarının `d49-torch/fp32/int8/fp16/m0-pipeline/m3-*.json` düzenini
koruyun. Ağsız tiny-model testleri export bağımlılıklarını da gerektirir;
üstteki test komutlarında `--extra export` bu nedenle bulunur.
