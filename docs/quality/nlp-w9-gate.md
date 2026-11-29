# W9 / D41–D45 — çevrimdışı eğitim ve karşılaştırma kapısı

29.11.2026: W9 yazılım/çevrimdışı deney kabulü PASS. Üretime model geçişi onaylanmadı.
Gerçek cihaz/STT/provider ve bağımsız nihai NLP kabulü VERIFY_REQUIRED; ürün yayın kapısı BLOCKED.

## Uygulanan iş

- D41: Python 3.12 / uv kilidi; API’den izole CPU/CUDA eğitim ortamı ve model registry.
- D42: Gerçek M1 TF-IDF + üç lineer başlık; son kilitle yeniden koşuldu.
- D43: Türkçe offset/BIO hizalama, özel/devam/padding -100, 1.250 gerçek hizalama.
- D44: İki gerçek pretrained encoder safetensors üzerinden yüklenip tüm katmanları eğitildi.
- D45: Aynı split ID’lerinde M0/M1/M2 kalite, yanlış aday ve kaynak maliyeti raporlandı.

İki transformer için seed 42, 10 epoch, batch 8, accumulation 2, LR 5e-5, weight decay 0.01.
Slot cross-entropy + kategori cross-entropy + OOD cross-entropy toplamı kullanıldı.
Kategori/OOD ağırlıkları train frekanslarının karekök tersi; slot özel/devam token’ları ignore edilir.
Checkpoint seçimi yalnız dev strict slot F1 / kategori macro F1 / OOD macro F1 ortalamasıyla yapıldı.
Test hiçbir epoch veya hiperparametre seçimine katılmadı. 625 kaydın tamamı daha önce geliştirmede
görüldüğü için bu ayrım bağımsız genelleme iddiası oluşturmaz. Tek seed ve küçük destekler sınırlıdır.

## Aynı 94 test kaydındaki sonuçlar

| Model | Kategori macro F1 | OOD macro F1 | Ortak aday yüzey F1 | Ham strict slot F1 |
| --- | ---: | ---: | ---: | ---: |
| M0 | 0.2395 | 1.0000 | 0.8892 | N/A |
| M1 | 0.9670 | 0.7774 | N/A | N/A |
| distilbert-base-turkish-cased | 0.9762 | 1.0000 | 0.9469 | 0.9472 |
| bert-base-turkish-cased | 0.9943 | 1.0000 | 0.9595 | 0.9598 |

M1 slot çıkarmaz. M0 değerleri saf encoder sınıflandırması değildir: mevcut güvenli router,
vitrin/fallback ve belirsizlik politikasıyla sınırlıdır. Bu 22 kategorili tanı metriğindeki düşük
M0 kategori skoru, önceki canonical/çekirdek benchmark skoruyla aynı ölçüm değildir.
M0 normalized metin koordinatları kullandığından onun ham strict span metriği üretilmedi.
Ortak aday metriği alan + Türkçe küçük harf/boşluk düzenlenmiş yüzey kümesidir; canonical AST,
polarity, fiyat veya provider anlamını ölçmez. M0 material adayları mevcut malzeme kümesiyle ayrılır.
Aday karşılaştırması da ASR normalizasyonu ve etiket standardı farklarından etkilenebilir.

## Kazanım ve yeni hata

| Model | Dev: M0 kaçırdığı / kurtarılan / yeni yanlış | Test: M0 kaçırdığı / kurtarılan / yeni yanlış |
| --- | ---: | ---: |
| distilbert-base-turkish-cased | 32 / 22 / 24 | 35 / 30 / 21 |
| bert-base-turkish-cased | 32 / 25 / 15 | 35 / 32 / 18 |

Bu adaylar sözlüğün eksikleri, span standardı ve normalizasyon farklarını birlikte kapsar;
gerçek görülmemiş marka/genelleme dilimi diye sunulmaz. M2 testte kaçırılan alanları
iyileştiriyor fakat yeni yanlış adaylar da ekliyor. Model-adı span desteği yalnız 8:
Distil F1=0.6250, BERT F1=0.6667. OOD desteği yalnız 5; iki transformer ve M0 5/5,
M1 2/5 yakaladı. Train/dev/test F1’leri, alan bazlı metrikler ve hata ID’leri JSON’da.

## Maliyet ve tekrar üretim

| Model | Seçilen epoch | Eğitim s | Checkpoint MiB | GPU peak allocated MiB | Örneklenen RSS MiB | CPU p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| distilbert-base-turkish-cased | 9 | 48.99 | 257.62 | 1348.73 | 2383.78 | 51.63 |
| bert-base-turkish-cased | 8 | 107.64 | 422.12 | 2174.47 | 2459.89 | 102.80 |

Yerel CPU FP32, 2 thread, tokenizer dahil, 5 warmup/30 dev sorgusu; API/ağ/telefon gecikmesi değildir.
M0 ve M1 süreleri JSON’da ayrı tutulur. M1 üç başlık çalıştırır; görev kapsamları farklı olduğundan
tek bir eşdeğer throughput sıralaması yapılmaz. RSS batch sonlarında örneklenir; OS peak değildir.
GPU değeri allocator peak’idir; sürücü/toplam VRAM değildir. Checkpoint boyutu INT8/ONNX boyutu değildir.
Distil’in ilk tam koşusunda CPU p95 38.73 ms, tekrarında 51.63 ms; BERT 102.80 ms.
Fark yerel zamanlama değişkenliğini gösterir; donanımdan bağımsız SLA çıkarılmaz.

İki tam DistilBERTurk eğitimi aynı checkpoint SHA-256, loss/dev eğrisi, metrik ve tahmin hash’lerini
üretti. BERTurk bir tam koşu yaptı. İki model safetensors + kayıtlı encoder config’den tekrar
yüklenip gerçek dev batch tahminlerinde parity doğruladı. Gradient güncelleme atlaması sıfır.
İlk FP16 kurulum denemesi overflow nedeniyle epoch tamamlanmadan durdu; başarılı koşul sayılmadı.
GPU BF16 ile düzeltildi. Eğitim sürerken paralel ikinci CUDA Python süreci Windows commit belleği
sınırına takıldı; ağır süreçler sıraya alındı ve tüm testler sonrasında geçti. Sistem ayarı değiştirilmedi.

## Kanıt ve karar

- [Karşılaştırma JSON](nlp-w9-gate.json), [M1](w9-m1-final.json), [Distil](w9-distilberturk.json), [BERT](w9-berturk.json).
- [D43](w9-d43-alignment.md), [ML kurulumu/komutlar](../../ml/README.md), [ADR-0006](../adr/0006-ml-stack.md).
- Backend: Ruff format/lint, mypy, 184 test PASS; OpenAPI/TS parity, split/üyelik ve provider kanıt dosyası kontrolleri PASS.
- Frontend: Prettier, ESLint, TypeScript ve 21 suite / 97 test PASS.
- ML: kilitli training ortamı, Ruff format/lint ve 36 test PASS. CI küçük rastgele encoder kullanır;
  soket/DNS testte engellenir, pretrained ağırlık veya gerçek kullanıcı verisi indirilmez.
- Yerelde 4 PostgreSQL entegrasyonu çalıştırılmadı; uzak CI’nin ayrılmış geçici PostgreSQL işi bunları kontrol eder.
- Uzak CI sonucu commit’e bağlı GitHub Actions koşumundan izlenir; yerel PASS uzak CI sonucu değildir.

İlk uzak CI’da OpenAPI snapshot kontrolü 413/422 açıklamalarının Python ortamına
bağlı varsayılan adları yüzünden başarısız oldu. Diagnostic diff eklendi; iki endpoint’in
açıklamaları mevcut sözleşme metnine sabitlendi. Regresyon testi `http.client.responses`
adlarını değiştirerek OpenAPI/TS/mapping çıktılarının sabit kaldığını doğrular.

Gate-NLP-C çevrimdışı deney/değerlendirme kapsamı tamamlandı. Distil yalnız W10/D46 kural öncelikli
hibrit aday çalışmasına ilerler; üretime alınmaz. BERTurk referans olarak kalır. W10’da kalibrasyon,
ONNX eşdeğerliği/maliyet ve güvenli fallback ölçülür; gerçek cihaz ve bağımsız kabul açık kalır.
API, fiyat/NOT/OR ve provider davranışı bu adımda ML’ye devredilmedi.
