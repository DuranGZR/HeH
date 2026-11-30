# NLP shadow izleme — W11/D54

Durum: 30.11.2026, yerel yazılım. Ek izleme servisi, metrics HTTP endpoint'i veya
otomatik alarm kurulmadı. Mevcut JSON log altyapısı kullanılır; canlı altyapı
bağlantısı/retention/alarm doğrulaması operasyon kabulünde yapılır.

`app.state.nlp_metrics.snapshot()` aynı API process'i içinde thread-safe snapshot
verir. `nlp_shadow_metrics` JSON olayı her **64 observation** veya önceki emit'ten
**60 saniye sonraki ilk observation** sırasında yazılır. Boşta periyodik timer yoktur;
shutdown'da kalan güncellemeler flush edilir. Startup başarısızlığı hemen emit edilir.
Log seviyesi INFO'yu engelliyorsa aggregate log da görünmez. Sayaçlar process ömrü
boyuncadır; restart'ta sıfırlanır. Her process_id ayrı izlenir; snapshot'lar toplanmaz,
aynı process ömründeki ardışık değerlerin farkı alınır. PID ile birlikte log
kaynağının restart sınırı da izlenir; container restart'ında PID tekrar kullanılabilir.
Eşzamanlı emit'ler sırasız ulaşırsa observation toplamı azalan eski snapshot'tan
negatif rate üretilmez. Toplama/sıralama log toplayıcının sorumluluğudur.

| Alan | Anlam |
| --- | --- |
| `outcomes.compared` | Doğrulanmış model yanıtı; M0 kullanıcıya açık |
| `busy` | Model dolu, kuyruk yok, hızlı M0 fallback |
| `timeout` | 120ms bütçesi doldu; worker kill ve shadow disable |
| `unavailable`, `error` | Worker/protokol hatası; shadow disable |
| `startup_unavailable` | Hash/yükleme/warmup/startup başarısız; M0 açık |
| `disabled` | Opt-in shadow kapandıktan sonra M0 ile karşılanan çağrı |
| `duration_ms.count/sum/max` | Denenen karşılaştırma veya busy/hata süresi; M0/HTTP süresi değil |
| `cumulative_buckets_le` | <=5/10/25/50/100/120ms ve +Inf kümülatif adetleri |
| `candidates/review/covered_by_rule` | Başarılı karşılaştırmaların mention adetleri; doğruluk değil |

`candidate_model_version` ve `manifest_sha256` sabit izinli aday kimliğidir;
snapshot'ta bulunmaları modelin yüklendiğini göstermez. `compared` ve parse
yanıtındaki `onnx_model_version` gerçek çalışmayı ayırır. Pure rules adapter'ı
shadow sayaçlarını artırmaz; toplam parse trafiği için HTTP request logları kullanılır.

Önce farklardan `attempts=compared+busy+timeout+unavailable+error` hesaplanır.
Sıfır denominator'da oran üretilmez. `busy/attempts` kapasite baskısını;
`(timeout+unavailable+error)/attempts` başarısız karşılaştırmaları gösterir.
`review/candidates` yalnız mention yönlendirme oranıdır; precision/recall değildir.
Histogram yalnız bucket sınırlarıyla p95 aralığı verir; kesin p95 diye sunulmaz.
350ms HTTP bütçesi HTTP duration loglarından ayrıca değerlendirilir.

Timeout/error/startup hatasında otomatik M0 fallback'i ve health `rules` durumunu
kontrol et. Busy oranı artarsa önce toplam API p95/CPU/RAM ve worker başına model
kopyalarını incele; otomatik worker çoğaltma yoktur. Yeni alan/kategori drift'i
bu sayaçlardan kanıtlanamaz: bağımsız etiketli, PII temizliği ve izin koşullarını
sağlayan offline veriyle değerlendirme gerekir. İncelemeden threshold/kalibrasyon
açılmaz. [Model kartı](model-card.md), [veri kartı](dataset-card.md),
[rollback](../runbooks/nlp-rollback.md).

Sabit outcome etiketleri ve yedi bucket dışında query/category/user/request
etiketi tutulmaz. Snapshot sorgu, span, score, dosya yolu veya exception saklamaz;
genel log formatının mevcut request_id korelasyonu ayrı kalır. Sunucu snapshot'ı
yeni kullanıcı geçmişi ya da eğitim verisi kaynağı değildir.
