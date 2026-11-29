# W10 / D46–D50 — NLP Gate D

29.11.2026: **W10 çevrimdışı yazılım/deney ve model seçim işi tamamlandı.**
**Ürün yolu: M0. Üretime ML geçişi: ONAYLANMADI.**
**W11 serving/shadow geliştirme adayı: DistilBERTurk ONNX FP32.**
[ADR-0007](../adr/0007-nlp-model-decision.md) seçim kararını ve yeniden değerlendirme
koşullarını kaydeder. Yazılım, veri bütünlüğü ve ürün kabulü ayrı değerlendirilir.

## Haftanın çıktıları

| Adım | Uygulanan iş ve kanıt | Kabul sonucu |
| --- | --- | --- |
| D46 | [Kural kilitli aday grafiği](w10-d46-hybrid.md), hash doğrulamalı gerçek checkpoint inference | 625/625 etkin graf aynı; aktif ML koşulu yok |
| D47 | [31 kavram / MiniLM deneyi](w10-d47-semantic.md), 2.731 gold-span/challenge örneği | Deney PASS; güvenli cutoff yok, otomatik semantik kapalı |
| D48 | [Kalibrasyon ve inceleme politikası](w10-d48-calibration.md), ayrı dev fit/seçim grupları | Yazılım/ölçüm PASS; sigmoid ve alan eşikleri onaylanmadı |
| D49 | [Üç ONNX export/parity/RAM/ablation](nlp-ablation.md) | FP32/FP16 runtime PASS; INT8 parity FAIL |
| D50 | [Model/runtime ADR'si](../adr/0007-nlp-model-decision.md) | M0 devam; FP32 W11 adayı; üretim geçişi kapalı |

Başarısız sigmoid/cutoff/INT8 sonuçları gizlenmez; deneyin tamamlanması, ilgili
model özelliğinin kabul edildiği anlamına gelmez. M3'ün tüm 625 etkin grafiği M0
ile aynıdır. 245 mention incelemesi kullanıcıya eklenmiş filtre veya UI güven
yüzdesi değildir. Kanıtlı etkin kalite artışı olmadığından D50'nin açık M0
fallback koşulu uygulanmıştır; kalite kapısı gevşetilmemiştir.

## Veri bütünlüğü

- Ana 625 kayıt ve 437/94/94 split üyeliği korunur; üyelik kilidi ve kaynak
  hash'leri doğrulandı. Cross-split şablon/skeleton kesişimi sıfır.
- D47'de bir challenge etiket düzeltmesi gerekçeli
  [inceleme kaydına](d47-challenge-label-review.json) işlendi; önceki sürüm
  `data/annotations/archive/d47-semantic-v1-pre-review/` altında korunur.
- Gold, parser/model çıktısıyla değiştirilmedi. Belirsiz kalibrasyon ankrajları
  gerekçeli dışlandı; eksik destek varmış gibi eşik üretilmedi.
- Checkpoint/tokenizer/ONNX/policy ve ölçüm girdileri SHA256 ile bağlıdır.
  D49 öncesi kaynak kod kopyaları eski kanıt hash'leri için arşivlendi.
- Mevcut test split'i geliştirmede görülmüştür. Bu kontroller bağımsız kabul
  veya gerçek ses verisi doğrulaması değildir.

## Yazılım kalite kontrolleri

- Backend: Ruff format/lint, mypy, **232 test PASS**; 4 PostgreSQL integration
  testi yerel unit koşumunda seçilmez. OpenAPI/TypeScript/mapping sözleşme
  eşliği, split/üyelik ve versioned provider kanıt kontrolü PASS.
- ML: kilitli training/export ortamı, Ruff format/lint, **53 test PASS**.
  CI pretrained model indirmez; yerel küçük encoder ile gerçek export ve
  subprocess testi yapar. Torch/Transformers ORT worker'ına/API'ye taşınmaz.
- Frontend: Prettier, ESLint, TypeScript ve **21 suite / 97 test PASS**.
- Uzak CI sonucu bu haftanın PR/commit'ine bağlı Actions koşumundan doğrulanır.
  Yerel PASS, uzak CI veya PostgreSQL integration PASS anlamına gelmez; ana
  dala birleştirme için zorunlu `CI Gate` sonucu beklenir.

## Ürün/cihaz kabulü ve devam

Gerçek iOS/Android/STT/provider, fiziksel kalıcılık ve bağımsız nihai NLP kabulü
**VERIFY_REQUIRED**. Canlı deploy/yük/pilot/yayın kabulü tamam değil; yayın
kapısı **BLOCKED**. Fiziksel testler kullanıcının talimatıyla kodlama sonundadır.

API `nlp_mode=rules` ile kalır; shadow/hybrid config henüz reddedilir. Bu hafta
serving adapter veya shadow rollout yapılmadı. **Sıradaki iş W11/D51**:
seçilen FP32 için artifact registry, ONNX adapter, eksik/bozuk artifact fallback
ve Torch'suz API import doğrulaması. D52–D55 provenance/timeout/shadow/rollback
adımları ana plandaki kabul koşullarıyla açık kalır.
