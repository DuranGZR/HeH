# W9 / D41–D42 — İlk gerçek M1 eğitimi

Tarih: 29.11.2026. İzole `ml/` ortamı Python 3.12.16 ve `uv.lock` ile kuruldu.
API bağımlılıklarına ML paketi eklenmedi. Karakter 3–5 gram TF-IDF ve üç ayrı
dengeli LogisticRegression modeli kategori, niyet ve OOD için eğitildi.
Sabit C=4, seed=42, max_iter=1000; bu koşuda hiperparametre araması yapılmadı.
TF-IDF ve modeller yalnız 437 train kaydına fit edildi. 94 dev ve 94 test yalnız
ölçüldü. Bu kümelerin tümü geliştirmede görülmüş olduğu için sonuçlar bağımsız
genelleme veya ürün kabulü olarak sunulmaz. Fiyat/NOT/OR kararları modele devredilmez.

## Veri incelemesi

- Sekiz sorguda açık `mont/kaban` adı bulunmasına rağmen kategori boştu.
  Cinsiyetsiz `mont` kategorisi ve kendi metin offset'iyle kategori span'i eklendi.
  Cinsiyet, fiyat, NOT, intent ve conflict etiketlerine dokunulmadı.
- Golden'da 26 sorgunun kategori içine gömülü açık özelliği eksikti. Daha önce
  rehberde belirlenen niteleyici kuralı aynı şekilde uygulandı; fiyat/negatif
  beklentiler değiştirilmedi. Parser çıktısı etikete kopyalanmadı.
- Önceki kaynak/manifestler `data/{annotations,manifests}/archive/v1.2-pre-ml-review/`
  ve golden `backend/tests/golden/seed.pre-ml-review.jsonl` içinde korundu.
  Kayıt bazında önce/sonra: `pre-ml-label-review.json`.
- 437/94/94 üyelikleri değişmedi. Etiket değişimi mevcut greedy yeniden bölücünün
  dağıtımını etkileyebildiğinden `split-membership-v1.json` kilidi eklendi.
  Manifest 1.3.0; hash'ler, dağılımlar ve test kayıt hash'i yenilendi.
  Kilit kaynakları eksik/tekrarlı ID veya bölünmüş ilişkili grup içeremez;
  mevcut near-duplicate/skeleton/golden sızıntı denetimi yine çalışır.

## Deney ve doğrulama

Komut: `cd ml; uv run python -m heh_nlp.train_linear --output artifacts/m1-2026-11-29-final`.
Model ve tam metrikler bu Git dışı dizindedir. Deney kodu/kilit/korpus hash'leri,
Git SHA ve dirty durumu, ortam sürümleri, yanlış tahmin ID'leri kaydedildi.
Kaynak kod/kilit testleri ve küçük gerçek model eğitimi CI `Offline ML Quality`
işine eklendi; CI ağırlık indirmez, büyük eğitim yapmaz, yayın yapmaz.

Yerel kontroller: backend 180 test, frontend 97 test ve izole ML 2 test PASS;
Ruff/ESLint/Prettier/mypy/TypeScript, sözleşme, veri/split ve kanıt matrisi
dosya kontrolleri PASS. Dört PostgreSQL entegrasyonu ve gerçek cihaz testleri
çalıştırılmadı. Uzak CI işi henüz çalıştırılmadı; commit/push/deploy yapılmadı.

Etiket ve veri bütünlüğü, model eğitimi ve ürün kabulü ayrı tutulur. Niyet ve OOD
sonuçları zayıf; eğitim verisinde tam skor ile değerlendirme farkı belirgin.
Model API'ye eklenmedi ve production adayı olarak açılmadı. Tek seed denenmiştir.

## Sonraki iş

D43 token/etiket hizalama, ardından D44 DistilBERTurk fine-tuning ve BERTurk
referansı, D45 karşılaştırma. Model kaynak/revision/lisansları `ml/models/registry.json`
içinde resmî Hugging Face API metadata'sıyla doğrulandı. Yerel mevcut Torch CPU
sürümüdür; GPU/CUDA eğitim ortamı ve transformer fine-tuning bu işte tamamlanmadı.
Model/kategori/cinsiyet etiket standardının kalan farkları ve bağımsız nihai kabul
verisi açık kalır. Fiziksel testler kullanıcı talebiyle son aşamaya bırakıldı.

Kaynaklar: [scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html),
[DistilBERTurk](https://huggingface.co/dbmdz/distilbert-base-turkish-cased),
[BERTurk metadata](https://huggingface.co/api/models/dbmdz/bert-base-turkish-cased).

## Ölçülen sonuçlar — 94 dev / 94 test, geliştirme verisi

| Görev | Train macro F1 | Dev macro F1 | Test macro F1 | Test accuracy |
| --- | ---: | ---: | ---: | ---: |
| category | 1.0000 | 0.9603 | 0.9670 | 0.9574 |
| intent | 1.0000 | 0.6545 | 0.6727 | 0.9043 |
| ood | 1.0000 | 0.8694 | 0.7774 | 0.9681 |

OOD pozitif test dilimi yalnız 5 sorgudur; recall=0.4000 (2/5). Yüksek toplam accuracy bu eksikliği gizlememelidir.

Eğitim wall=1.73s, CPU=2.05s. Üç başlık + TF-IDF yerel tek-sorgu p50=0.88ms, p95=1.20ms; ağ/API/telefon gecikmesi değildir.

Python tracemalloc peak=109.7 MiB; native tahsisler dahil toplam RAM değildir. Artifact=3.35 MiB, SHA-256 `4752418dabb34d81e4417cbd200dea37a67b25af824ca4b3153cb9b78c300bc2`.
