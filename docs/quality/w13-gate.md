# W13 / D61–D65 — Widget kapısı

30.11.2026. **Yazılım kapsamı TAMAMLANDI; Gate-Widget BLOCKED.**
Fiziksel iOS/Android signoff, Xcode/tam native app kurulumu ve OS launch/crash
ölçümleri `VERIFY_REQUIRED`; kullanıcının telefon ertelemesi bu kabulü kaldırmaz.

| Gün | Tamamlanan yazılım | Açık kabul |
| --- | --- | --- |
| D61 | Gerçek native-intent girişi, canonical allowlist, cold/warm ve tekrar tıklama izolasyonu | OS URL teslimatı |
| D62 | iOS small/medium iki eylem, ilk görünüm registry, tema/etiket/font | Xcode ve gerçek iPhone |
| D63 | Android small/medium RemoteViews, direkt activity PendingIntent, CNG ve SDK derleme | Tam APK/launcher/arka plan restart |
| D64 | Yaşam döngüsü, izin reddi, eski HTTP/mikrofon iptali, tema ve erişilebilir kaynaklar | Cihaz font/VoiceOver/TalkBack/güncelleme |
| D65 | İki URI E2E akışı, sınırlı JS launch ölçümü, kabul raporu ve CI adımları | Fiziksel tap → review, gerçek cold-start ve crash raporu |

Yerel kontrol: frontend format/lint/TypeScript ve **27 paket / 199 test PASS**;
backend **390 test**, izole ML **53 test PASS**. Dört PostgreSQL testi bu haftaki
yerel koşumda çalıştırılmadı; W12 uzak CI sonucu ayrı tarihsel kanıttır.
OpenAPI/TS parity ve W12 provider gate hâlâ PASS; veri/gold veya NLP model kararı değişmedi.

Gerçek Expo mod zinciri idempotence ve manifest koruma testi PASS. Android 36 SDK
ile kaynak compile/link ve üç Java dosyası derlendi; iOS registry gerçek installed
widget compiler'ıyla üretildi. iOS/Android/web Expo production export ve config
introspection PASS. Bunlar native app kurulum veya cihaz kabulü değildir.

## D65 ölçüm sınırı

`src/services/widgets/launchMetrics.ts`: native-intent JS'e ulaştığı an ile search
ekranının commit effect'i arasında monotonic süre ölçer. En çok 32 process-memory
örneği tutar; yalnız mode, initial ve durationMs içerir. URI/sorgu/transkript veya
kalıcı ID saklamaz, ağ/log gönderimi yoktur. Önceki/superseded ve tekrar tamamlanan
launch örnekleri kaydedilmez. Getter kopya döndürür.

Bu ölçüm OS process başlatma, extension/launcher gecikmesi veya ekranın fiziksel
çizimini kapsamaz. Gerçek cold-start p50/p95 ve crash-free oranı bu görevde
ölçülmedi; test ortamı süresi cihaz ölçümü gibi raporlanmadı. Son telefon turunda
OS launch araçları ve crash loglarıyla ayrıca ölçülür.

Kaynaklar: [kontrat](../contracts/widget-links.md), [iOS](ios-widget.md),
[Android](android-widget.md), [matris](widget-matrix.md), [ADR](../adr/0002-native-widgets.md).
[Hash ve kontrol sonuçları](w13-verification.json) kaynakları ve kabul sınırını kaydeder.
CI tanımı yeni widget kontrollerini içerir; bu değişiklikler için uzak CI `NOT_RUN`.
Commit/push/deploy yapılmadı. Sonraki plan kapsamı W14; bu görevde başlatılmadı.
