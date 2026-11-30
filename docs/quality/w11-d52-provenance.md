# W11 / D52 — API model kimliği ve span provenance

Tarih: 30.11.2026. **Yerel yazılım/sözleşme kabulü PASS.** D51–D52 çalışma ağacı
henüz commit/push veya uzak CI görmedi. Ürün M0 kullanır; ML rollout onayı değildir.

## Değişiklik

Ortak `QueryUnderstandingResult` kural sonucunu, sunucu içi inceleme grafiğini ve
başarılı ONNX çalışmasının sürümünü taşır. M0 ve ONNX adapter'ları aynı `analyze()`
portunu uygular; eski `.parse()` çağıranları aynı `LogicAssemblyResult` alır.
`/api/v1/search/parse` adapter'ı dependency üzerinden alır; varsayılan dependency
M0'dır. ONNX API bağlantısı kontrollü test override'ıyla doğrulandı; konfigürasyonda
model/shadow açılmaz. Deadline/kill switch D53 kabulüdür.

Yanıta opsiyonel/nullable `onnx_model_version` eklendi. JSON yanıtında M0 için
null, başarılı ve doğrulanmış inference için registry sürümü bulunur. Artifact
yüklenemez veya inference/aday doğrulaması başarısız olursa null kalır. Bu alan
modelin aktif filtre ürettiği anlamına gelmez; `parser_version` kuralları üreten
parser'ın gerçek sürümüdür. Sadece yapılandırılmış fakat çalışmamış model bildirilmez.

Span provenance için mevcut `intent.criteria[].provenance`, `source_span`,
`span_start`, `span_end` ve `intent.span_coordinate_space=normalized_query`
sözleşmesi korunur. İnceleme grafiği, ham ML score'ları ve bağlanmamış adaylar
HTTP yanıtına veya aktif filtrelere eklenmez. Kategori, NOT/OR, fiyat ve unparsed
M0 ile aynıdır. Veri/gold etiketleri değiştirilmedi.

`/resolve` intent'i yeniden parse etmeden işler; `user_edit` ve kalan `rule`
kaynaklarını korur. Request'te model sürümü veya parse modu gönderilemez; extra
alanlar 422 olur. Parse metadata'sı resolve cevabında yeni bir çalışma gibi
sunulmaz. Frontend canlı düzenlemede özgün parse kimliğini korur. Kaydedilmiş
geçmiş yalnız intent içerdiğinden replay yeni parser/model sürümü uydurmaz:
yerel görünüm `parser_version=not-run`, model null kullanır.

HTTP `/v1` ve intent schema `2.0.0` korunur; değişiklik eklemelidir. Eski yanıtlar
model alanı olmadan okunabilir; generated TS alanı opsiyoneldir. OpenAPI snapshot,
TS kontratı ve demo transport birlikte güncellendi. Yeni UI veya DB migration yoktur.

## Kanıt

- **287 backend unit testi PASS**; D52'nin 14 testi sürüm/null/fallback, kaynak
  span'ı, eski payload uyumu, başarılı adayın filtre yetkisi olmaması, edit-only
  resolve ve 422 metadata/provenance doğrulamasını kapsar.
- **23 frontend suite / 113 test PASS**; iki yeni test model sürümü/null ve
  provenance bilgisinin client parse/resolve aktarımını doğrular. Eski yanıtta
  alanın eksik olması ve geçmiş replay'inde yeniden parse yapılmaması da test edilir.
- Ruff format/lint, strict Mypy, Prettier/ESLint/TypeScript ve OpenAPI/TS parity PASS.
- Split/kaynak/437–94–94 üyelik ve provider evidence kontrolleri PASS.
- Gerçek hash doğrulamalı FP32 runtime, test dependency override'lı HTTP parse
  yolunda **625/625** geliştirme sorgusunu doğru model sürümüyle döndürdü;
  **625/625 M0 intent'i**, **2.763 rule provenance** ve **1.803 indexed source span**
  korundu. Torch/Transformers yüklenmedi. [Sonuç ve hash JSON'u](w11-d52-provenance.json).

Bu HTTP kontrolü FastAPI TestClient üzerinden yereldir; canlı deploy, TLS veya
bağımsız NLP kabulü değildir. D52'de PostgreSQL entegrasyonları, ML eğitimi,
native export ve Docker build tekrarlanmadı; bunların D51/denetim kanıtı ayrı kalır.
D53 timeout/p95 ve shadow kabulü henüz yoktur. Fiziksel cihaz/provider kabulü
`VERIFY_REQUIRED`, yayın kapısı `BLOCKED` kalır.
