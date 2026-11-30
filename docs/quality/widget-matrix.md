# W13 / D64 — Widget kabul matrisi

30.11.2026. Otomatik yazılım kontrolleri ile fiziksel OS kabulü ayrı tutulur.

| Senaryo | Otomatik kanıt | iOS / Android cihaz |
| --- | --- | --- |
| Initial ve sonraki URL → doğru ses/yazı | Native-intent + parser testleri PASS | VERIFY_REQUIRED |
| Aynı widget'a tekrar dokunma | Yeni ekran, taslak temizliği, mikrofon iptali PASS | VERIFY_REQUIRED |
| Arama route'undan ayrılma/geri dönüş | Blur'da mikrofon iptali ve dönüşte otomatik başlamama PASS | VERIFY_REQUIRED |
| Bekleyen HTTP yanıtından sonra yeni giriş | Abort ve geç yanıt izolasyonu PASS | VERIFY_REQUIRED |
| Mikrofon kendiliğinden başlamaz | İzin isteği/start sayacı ve idle ekran PASS | VERIFY_REQUIRED |
| İzin kalıcı reddedilmiş | Ayarlar ve yazı fallback'i PASS | VERIFY_REQUIRED |
| Small/medium iki farklı hedef | Derlenmiş iOS layout + native Android resource/provider PASS | VERIFY_REQUIRED |
| Açık/koyu tema | iOS dört layout koşulu; Android day/night kaynakları derlendi | VERIFY_REQUIRED |
| Büyük fontlar ve erişilebilir hedef | Semantik font/sp, etiket ve 44pt/48dp tanımı PASS | VoiceOver/TalkBack ve taşma VERIFY_REQUIRED |
| CNG tekrar üretim/güncelleme | Manifest korunur, private receiver'lar tekil; PASS | Kurulu app upgrade/reboot VERIFY_REQUIRED |
| Widget ekleme/kaldırma/resize | Kaynak ve handler'lar mevcut | VERIFY_REQUIRED |
| Gerçek launcher → review ve OS cold start | E2E akışları/JS ölçüm noktası hazır | VERIFY_REQUIRED |

Telefon turunda her iki OS için model/OS/build, widget boyutu/tema/font, cold/warm
durumu ve gözlenen sonuç kaydedilecek. Başarısız tıklama veya crash açık FAIL olur;
iki platform signoff olmadan Gate-Widget açılamaz. Ham cihaz logları ve kişisel
veri Git'e alınmaz; temizlenmiş kabul özeti kaydedilir.

`e2e/widget-text.yaml` ve `widget-voice.yaml` canonical URI teslimatını sınar.
Launcher'da gerçek widget'a dokunma kanıtının yerine geçmez; Maestro bu görevde
kurulu/çalıştırılmış değildir. Kullanıcı kararıyla tüm fiziksel testler kodlama sonundadır.
