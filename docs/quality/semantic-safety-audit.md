# HEH — Semantik güvenlik düzeltmesi ve plan v3.0

Tarih: 25 Kasım 2026. Bu kayıt yerel çalışma kopyasını kapsar; commit/push/deploy yapılmadı.
Bu raporun yazıldığı tarihte v3.0 planı kullanılıyordu. Kullanıcının 29.11.2026
kararıyla S00–S12 planı iptal edildi; yetkili ana plan yeniden W1–W18 / D01–D90
düzenindedir. Bu rapordaki kod düzeltmeleri ve test kanıtları tarihsel kayıt olarak korunur.

## Düzeltilen davranışlar

| Önce | Şimdi | Kanıt |
| --- | --- | --- |
| `Nike istemem` pozitif Nike filtresi olabiliyordu | Negatif kriter/UNSUPPORTED; Nike pozitif parametresi yok | `test_excluded_nike_never_becomes_a_positive_filter` |
| `1 milyon` 1 TL olabiliyordu | 1.000.000 olarak ayrıştırılır | `test_million_is_scaled_and_unspecified_gender_is_never_invented` |
| Genel `mont`, erkek vitrini açabiliyordu | Genel mont; açık erkek ipucu olmadan `wg=2` yok | Aynı regresyon |
| Kesin/ondalıklı sınır yuvarlanıyordu | `prc`'ye zorlanmaz; UNSUPPORTED görünür | `test_unrepresentable_or_soft_price_is_never_claimed_as_an_exact_filter` |
| Yaklaşık tercih kesin aralığa dönüşüyordu | QUERY_ONLY; kullanıcı kesin aralık seçebilir | Aynı regresyon |
| Tanınmayan özellik kaybolabiliyordu | `unparsed` görünür; düzenleme sonrası da korunur | `test_unknown_feature_remains_visible_and_survives_edit_without_restoring_deleted_price` |
| Marka AND, provider OR'a çevrilebiliyordu | Uygulanamayan mantık açıkça raporlanır | `test_and_brands_and_cross_category_or_are_not_silently_changed_into_filters` |
| Karma veya eksik OR/dışlama kesin filtrelenebiliyordu | Abstain; kesin filtre yerine inceleme/metin | `test_unresolved_boolean_scope_does_not_produce_definite_filters` |
| Büyük sayı/boş fiyat aralığı 500 verebiliyordu | Kontrollü doğrulama veya çelişki; 500 yok | Sayısal uç durum testleri |
| Bozuk resolve ID şekli TypeError verebiliyordu | 422 | `test_malformed_logic_group_ids_return_422_instead_of_500` |
| Ölçüm parser'ın kaçırdığı negatifleri göremiyordu | Doğru etiket negatifleri pozitif sonuçla karşılaştırılır | `test_negation_evaluation_uses_gold_not_only_parser_polarity` |
| Fiyat ölçümü kesinlik alanlarını yok sayıyordu | Açık etiketlenmiş dahil/hariç bilgisi karşılaştırılır | `test_price_evaluation_distinguishes_strict_from_inclusive_gold` |
| ASR offset'lerinin hangi metne ait olduğu belirsizdi | `span_coordinate_space=normalized_query` | `test_asr_offsets_explicitly_reference_normalized_text` |
| Eksik expiry süresiz geçerliydi; fiyat kanıtı koddaydı | Eksik/geçmiş expiry kapalı; fiyat snapshot'ta | Expiry regresyonları |
| Snapshot içerik bütünlüğü kontrol edilmiyordu | SHA-256 uyuşmazlığında yükleme reddedilir | `test_snapshot_checksum_rejects_tampering` |
| HTTP zaman aşımı header gelince bitiyordu | Body tüketimi ve iptal aynı deadline içinde | Frontend API istemci testleri |
| Uygulanmamış modlar aktifmiş gibi dönebiliyordu | Rules dışı modlar mevcut config'te reddedilir | `test_unimplemented_modes_cannot_be_reported_as_active` |

Belirsizlik ve çelişki ayrıdır; çekimserlik güvenli davranış olabilir, doğru anlama ölçümü yerine geçmez.

## Kaliteyi saklamayan değerlendirme

227 golden örnek geliştirme regresyonudur. 19 cinsiyetsiz kategori etiketi düzeltildi;
orijinal v1.0 dosyası saklandı. Eşikler düşürülmedi, sorgular kolaylaştırılmadı.
Provider'ın dahil fiyat davranışını sınayan eski URL senaryolarında metinler açıkça
`en fazla/en az` yapıldı; `<`/`>` için ayrıca uygulanmama testleri bulunur.

625 örneklik korpusta genel kalite hâlâ yayın hedeflerinin altındadır. Güncel,
yeniden üretilebilir sayılar `nlp-w8-gate.md` dosyasındadır. Veri bütünlüğü PASS,
ürün yayın kabulü BLOCKED. Negatif sızıntı kontrolünün bu korpusta geçmesi,
olumsuzluk kapsamının bütün sorgularda doğru anlaşıldığı anlamına gelmez.

Split 1.1.0 üyelikleri 437/94/94'tür. Anotasyonun nullable kesinlik alanları
canonical hash'i değiştirdi; eski manifest arşivlendi. Yeni bağımsız kabul seti ve
625 örnekte fiyat/kapsam etiket incelemesi S01 işidir.

## Yerel sonuçlar

- Backend unit/property/golden: **125 passed**, 4 integration ayrı koşuldu.
- İzole PostgreSQL 17 entegrasyonları: **4 passed**; geçici konteynerler kaldırıldı.
- Frontend: **20 test paketi / 87 test passed**.
- Ruff format/lint, Mypy, Prettier/ESLint/TypeScript, OpenAPI/TS/mapping parity,
  deterministik split ve 18 provider kanıt kaydı doğrulaması PASS.
- Uzak GitHub Actions ve fiziksel native test sonucu iddia edilmez.

## Doğrulama kapsamı

- Backend: Ruff, Mypy, unit/golden/Hypothesis, kontrat ve mapping checksum kontrolleri.
- Frontend: Prettier, ESLint, TypeScript, Jest; native cihaz testi değildir.
- PostgreSQL: sadece bu iş için oluşturulmuş ayrı, geçici PostgreSQL 17 konteyneri;
  migration upgrade/downgrade, sahiplik ve DB'den bağımsız arama testleri. Konteyner kaldırıldı.
- Veri: split tekrar üretimi, sızıntı ve 18 kayıtlık mevcut provider kanıt matrisi.
- Belgeler/kanıtlar Git'te sürümlenebilir; özel veriler için `docs/private/`, `evidence/private/` dışarıda.
- Başlangıçtaki `frontend/package.json` ve lockfile değişiklikleri korunmuştur.

## Hâlâ yapılmayanlar / ürün blokları

Gerçek iOS/Android mikrofon ve izin testi, native imzalı build, fiziksel mobil Trendyol
filtre doğrulaması, yeni bağımsız kritik kabul verisi, yerel geçmiş, Android widget,
gerçek yük/ağ testleri ve yayın işletimi tamamlanmış değildir.

Bu turda model eğitilmedi; yeni bağımlılık eklenmedi. Donanım veya mağaza testi
mock/unit testlerle tamamlandı gösterilmedi. Mevcut üçüncü taraf deprecation
uyarıları kurulu bağımlılıkların sonraki bakım işidir; yeni paketle bastırılmadı.

## Sıradaki iş

S00 SOFTWARE_PASS. Sıradaki adım S01: kritik fiyat kesinliği ve NOT/OR/kapsam
etiketlerinin elle incelenmesi. S02/S03 için gerçek cihaz kanıtı ayrıca gerekir.
