# W9 / D43 — Türkçe token/etiket hizalama

29.11.2026: D43 yazılım ve veri hizalama kabulü PASS. Bu sonuç model doğruluğu,
fine-tuning veya fiziksel cihaz kabulü değildir. D44/D45 açık kalır.

`ml/heh_nlp/data_collator.py` ham anotasyon metnindeki Unicode codepoint
konumlarını fast tokenizer `offset_mapping` ve `word_ids()` ile eşler. Metni
normalize etmez; NFC olmayan metni reddeder. Sekiz alan (category, brand, color,
size, gender, material, attribute, model), O dahil 17 sabit BIO etiketi kullanır.
Her kelimenin ilk parçası denetlenir; devam parçaları, CLS/SEP ve padding -100'dür.
Punctuation ayrı tokenizer kelimesi olduğunda aynı entity'nin I etiketini alır.

Fiyat/birim span'ları ham konumlarıyla doğrulanır fakat BIO hedefi değildir.
Markanın olumsuz anılması da marka adayıdır; polarity/NOT/OR ve fiyat anlamını
mevcut kurallar çözer. Bu modül provider filtresi veya API çıktısı üretmez.

Çakışma, bilinmeyen alan, geçersiz konum/surface, tokenizer kelimesini kesen
etiket, tokensız entity, yavaş tokenizer ve uzunluk taşması açık hata verir.
128 token sınırını aşan kayıt kesilmez. Bir hizalama hatası bile varsa hazırlık
train/dev/test dosyalarını yayımlamaz; hata ID'leri raporda kalır. Veri ve
etiketler değiştirilmedi. Mevcut çıktı dizini üzerine yazılamaz.

| Gerçek tokenizer | Train | Dev | Test | Hatalı kayıt | UNK | En uzun dizi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| dbmdz/distilbert-base-turkish-cased | 437 | 94 | 94 | 0 | 0 | 22 |
| dbmdz/bert-base-turkish-cased | 437 | 94 | 94 | 0 | 0 | 22 |

Toplam 1.250 hizalama; model başına 2.919 özel/devam token'ı maskelendi.
İki tokenizer bu korpusta aynı sonuçları verdi; bu, modellerin aynı başarıya
sahip olduğunu göstermez. Her biri farklı sabit model commit'inden yüklendi:

- DistilBERTurk: `8ecd4d034c2612d4c5940795b4f2552a9f3543d6`
- BERTurk: `b6e1de16c983e0f2c70664591ea3f22810072608`

Transformers 4.57.6, Tokenizers 0.22.2; Python 3.12 ortamı ve uv kilidi kullanıldı.
`trust_remote_code=False`, fast tokenizer zorunlu. Sadece tokenizer dosyaları
indirildi; Torch, model ağırlığı veya CUDA çalıştırılmadı.

`ml/artifacts/d43-verified` ve `d43-verified-offline` tekrarlarında tüm altı veri
dosyasının hash'leri, tokenizer varlıkları ve tam denetim raporları eşleşti.
Git dışındaki veri çıktılarının hash'leri ve denetim özeti
[JSON kanıtında](w9-d43-alignment.json) saklandı. Manifest, registry, uv.lock,
yükleyici/hizalama/hazırlık kodu ve tokenizer dosyaları hash'lerle izlenir.

Kontroller:

- `ml/`: `uv sync --frozen --extra tokenizer --dev`, Ruff format/lint PASS;
  `uv run --extra tokenizer pytest -q`: 29 PASS (M1 dahil).
- Testler gerçek yerel WordPiece tokenizer ve hazır Hugging Face collator ile
  Türkçe ek/model parçaları, emoji konumları, tüm BIO alanları, sağ/sol padding,
  hatalı span/metadata, kesmeme ve başarısız veri hazırlığını doğrular.
  Test sırasında soket/DNS erişimi engellenir; model indirme yoktur.
- `backend/`: `uv run python -m scripts.nlp.split_by_group --check`: PASS;
  437/94/94 üyelik ve test kaynak kilidi korundu. Çapraz split şablon çakışması 0.
- ML CI işi tokenizer ek bağımlılığını kurup aynı format/lint/test komutlarını
  çalıştıracak şekilde güncellendi. Uzak GitHub CI çalıştırılmadı.

625 kayıt daha önce geliştirmede görülmüştür; bağımsız kabul seti değildir.
Backend/frontend çalışma zamanı değiştirilmedi; bu adımda onların tüm testleri
tekrarlanmadı. Gerçek cihaz/STT/provider kabulü VERIFY_REQUIRED olarak kalır.
Sonraki iş D44: bütçeli DistilBERTurk fine-tuning, BERTurk referansı; D45'te
kalite/maliyet karşılaştırması. Mevcut API hâlâ M0 kullanır.

Kaynak: [Hugging Face token classification](https://huggingface.co/docs/transformers/tasks/token_classification).
Rehberdeki ilk parça/-100 yaklaşımı kullanıldı; otomatik truncation yerine
projenin veri bütünlüğü şartına uygun açık hata tercih edildi. Kurulu 4.57.6
collator kodu ve gerçek yerel padding davranışı ayrıca doğrulandı.
