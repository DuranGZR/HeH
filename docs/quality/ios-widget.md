# W13 / D62 — iOS widget

30.11.2026. **Yazılım/izole layout derlemesi PASS; Xcode ve cihaz VERIFY_REQUIRED.**

`HehQuickSearch` kimliği ve app-group korunur. Küçük widget'ta iki eylem dikey,
orta widget'ta yataydır: Sesli Ara ve Yazarak Ara. İkisi de canonical URI açar.
Boş alana dokunuş `widgetURL` üzerinden ses ekranını açar; ses kaydı başlatmaz.
Semantik SwiftUI fontları, açık/koyu palet, ayrı erişilebilir etiketler ve
padding sonrası en az 44pt eylem yüksekliği tanımlıdır. Büyük Dynamic Type
seviyelerindeki gerçek yerleşim ve VoiceOver sırası cihazda kontrol edilecek.

`app.config.ts` içindeki `ios.initialLayout`, gerçek widget kaynağını native
extension'ın ilk görünüm registry'sine bağlar. İlk kurulumda uygulamanın JS
tarafında ayrıca snapshot yayınlamasına ihtiyaç yoktur. `node
scripts/verify-ios-widget-registry.cjs`, kurulu expo-widgets 58.0.30'un kendi
Metro/Babel derleyicisini çalıştırır; configured isim, izole layout ve boş
başlangıç props'unu doğrular. Jest derlenmiş layout'un iki boyut/iki temadaki
eylem ağacını kontrol eder; native piksel render veya cihaz testi değildir.

Development build gerekir; Expo Go widget extension içermez. Windows'ta Xcode
derlenmedi. Son cihaz turunda gerçek iPhone'da ilk kurulum, widget ekleme,
small/medium iki eylem, uygulama kapalı/açık/arka planda, tekrar tıklama, fontlar,
VoiceOver, uygulama güncelleme ve kaldırma/yeniden ekleme doğrulanacak.

[Apple linking kuralları](https://developer.apple.com/documentation/widgetkit/linking-to-specific-app-scenes-from-your-widget-or-live-activity)
küçük ve daha büyük widget'larda Link hedeflerini destekler. İki ayrı küçük
widget gerektiren bir platform kısıtı varsayılmadı; tek widget kimliği yeterlidir.
