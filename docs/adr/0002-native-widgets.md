# ADR-0002: Expo SDK 58 Widget Yaklaşımı (`expo-widgets`) ve Native Fallback Şartları

- **Tarih**: 2026-11-24
- **Durum**: Accepted (Fiziksel Cihaz Doğrulaması: `VERIFY_REQUIRED`)

## Bağlam ve Gerçek Problemler

HEH'in P0 kullanıcı öyküsü (`US-09`), cihaz ana ekranındaki kompakt ve orta boy widget'lardan tek dokunuşla sesli (`heh://search?mode=voice`) veya yazılı (`heh://search?mode=text`) aramayı başlatmayı gerektirir. Widget kendi içinde mikrofon kaydı veya asenkron API çağrısı yapmamalı, yalnızca uygulamayı güvenli bir deep-link ile açmalıdır.

## Kısıtlar ve Alternatifler

1. **Expo Go ile Widget Geliştirme**: `expo-widgets` yerel extension hedefi (`WidgetKit` / Android `Glance`) gerektirdiğinden Expo Go'da çalışmaz; **Development Build (`expo-dev-client` + EAS)** zorunludur.
2. **Sıfırdan SwiftUI + Kotlin Glance Modülü Yazmak**: İlk gün bakım yükünü artırır ve Expo Continuous Native Generation (CNG) akışını karmaşıklaştırır.
3. **Expo SDK 58 `expo-widgets` (`~58.0.29`)**:
   - Kaynak incelemesinde (`node_modules/expo-widgets`) **iOS** tarafının `@expo/ui/swift-ui` üzerinden `widgetURL` (`WidgetURLModifier`) ve çoklu `Link` bileşenini (`destination="heh://search?mode=..."`) yerel olarak desteklediği, `com.apple.security.application-groups` (`group.com.heh.app`) ve `ExpoWidgetsTarget` extension hedefini config plugin ile otomatik ürettiği doğrulandı.
   - **Kritik Android Bulgusu**: `expo-widgets@58.0.29` içinde `enableAndroid: true` varsayılan olarak kapalıdır ve Android `Glance` etkileşimleri (`WidgetInteractionAction.kt`) şu an `actionSendBroadcast` (`WIDGET_INTERACTION_ACTION`) yayınlamaktadır; uygulama kapalıyken (`cold start`) doğrudan `ACTION_VIEW` deep-link başlatan bir `actionStartActivity` API'si pakette yer almamaktadır.

## Karar ve Gerekçe — W13 / 30.11.2026

- iOS için kurulu `expo-widgets@58.0.30` ve tek `HehQuickSearch` kimliği korunur.
  Küçük/orta widget'ın ikisinde de ses/yazı Link hedefleri vardır. `ios.initialLayout`
  kaynak dosyayı native ilk görünüm registry'sine bağlar. Semantik font, tema,
  erişilebilir etiket ve minimum 44pt hedef tanımlıdır.
- Android etkileşim kaynağında hâlâ `actionSendBroadcast` vardır. Broadcast yoluna
  cold-start garantisi verilmez; mevcut `enableAndroid:false` yalnız bu Expo yolunu
  kapatır. Android özelliği ayrı yerel CNG plugin ile uygulanmıştır.
- Plandaki yerel fallback, iki statik kısayol için yerleşik RemoteViews/AppWidgetProvider
  ile gerçekleştirilir. Glance bağımlılığı eklemek bu kapsamda fayda sağlamaz.
  Doğrudan explicit activity PendingIntent, immutable ve voice/text için ayrı URI
  kullanır; arka plan JS/servis/mikrofon/ağ ve periyodik update yoktur. İki boyutta
  iki eylem, 48dp hedefler ve day/night kaynakları vardır.
- `+native-intent` aynı doğrulamayı initial ve sonraki olaylarda uygular; process
  içi giriş anahtarı tekrar dokunmada eski arama/mikrofon/HTTP oturumunu yeniler.
  Search route blur olduğunda da mikrofon iptal edilir. Tam cihaz kabulü açık kalır.

## Olumlu ve Olumsuz Sonuçlar

- **Olumlu**: Tek TypeScript/Expo UI katmanında hızlı iOS WidgetKit desteği, temiz deep-link izolasyonu, Android doğrudan activity kısayolu ve bağımlılıksız native adaptör.
- **Olumsuz**: Windows geliştirme ortamında iOS/Android dev build donanım testi henüz koşulamadığı için fiziksel cihaz doğrulaması `VERIFY_REQUIRED` durumundadır.

## Ölçülecek Risk / Kanıt ve Geri Alma

- **Kanıt**: `npx expo config --type introspect` eklenti çözünürlüğü, `widgetDeepLink.test.ts` birim testleri, W13 gerçek iOS/Android soğuk/sıcak açılış matrisi.
- **Geri alma**: Android yerel plugin çıkarılırsa widget özelliği geri alınır; fiziksel kabul açılmaz. iOS için mevcut widget kimliği/URI sözleşmesi korunur.

## İlgili Belgeler

- [HEH_MASTER_PLAN_V2_NLP.txt](../../HEH_MASTER_PLAN_V2_NLP.txt) (W1 / D04, W13 / D61–D65)
- [d04-native-feasibility.md](../quality/d04-native-feasibility.md)

- [W13 yazılım/cihaz kapısı](../quality/w13-gate.md) · [widget kontratı](../contracts/widget-links.md)
