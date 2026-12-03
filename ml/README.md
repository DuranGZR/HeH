# HEH offline ML

API'den izole M1 / transformer eğitimi, ONNX export, kalibrasyon ve karşılaştırma araçları. Ürün arama yolunda varsayılan M0 kuralları çalışır; eğitim kodu runtime imajına eklenmez.

## Ortam ve public testler

```text
uv sync --frozen --extra training --extra export --dev
uv run --extra training --extra export ruff format --check .
uv run --extra training --extra export ruff check .
uv run --extra training --extra export pytest -q
```

Unit testleri sentetik, geçici örnekler ve küçük yerel model/tokenizer fixture'ları kullanır; ağ erişimi yasaktır. Araştırma korpusuna bağlı `private_data` testleri varsayılan kapsam dışıdır. Yerel korpus/manifest/review dosyaları mevcutsa `pytest -m private_data` ile ayrıca çalıştırılır.

## Özel araştırma girdileri

Kök `data/`, `docs/` ve `evidence/` klasörleri yereldir, Git ve EAS yüklemesine girmez. Eğitim araçlarının varsayılan manifest yolu `data/manifests/splits-v1.json` olarak korunur; gerçek korpus yoksa eğitim/veri gate'i açıkça hata verir. Korpus public CI'ı geçirtmek için başka klasöre kopyalanmaz veya sentetik bir başarı raporuyla değiştirilmez.

Model kaynak kimlikleri/revision'lar `models/` altındadır. Ağırlıklar `artifacts/` altında Git dışında kalır. Her deney yeni çıktı dizini, seed, kaynak/kod/lock hash'leri ve train/dev/test izolasyonu gerektirir. Çevrimdışı geliştirme skoru bağımsız ürün kabulü değildir; modelin aktif filtreye geçişi ayrı kalite/onay kapısıdır.

The frozen semantic concept catalogue keeps its reviewed source hash. If runtime aliases evolve, local reproduction requires the exact hash-named YAML input under `data/ontology/source-snapshots/`; the loader rejects missing or tampered snapshots. Experiment manifests record the actual resolved source file. New runtime aliases do not silently expand an old experiment or authorize provider filters.
