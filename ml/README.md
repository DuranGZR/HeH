# HEH — W9 çevrimdışı ML deneyleri

Bu ortam API'den ayrıdır. Python 3.12 ve `uv.lock` ile kurulur:

```powershell
cd ml
uv sync --frozen --extra training --dev --python 3.12
uv run --extra training pytest -q
uv run --extra training ruff format --check .
uv run --extra training ruff check .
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
Şimdiki API M0 kullanmaya devam eder. Sonraki iş W10/D46 kural öncelikli hibrit adaydır;
kalibrasyon ve ONNX kabulü bu haftanın dışında kalır.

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
