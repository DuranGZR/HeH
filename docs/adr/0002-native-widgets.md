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

## Karar ve Gerekçe

- **Güncel Strateji (25.11.2026; plan referansı 29.11 güncellendi)**: `frontend/app.config.ts` üzerinde `expo-widgets` (`~58.0.29`) iOS (`systemSmall`, `systemMedium`) için tanımlıdır; Android `enableAndroid: false` durumundadır. Android uygulaması yeniden etkinleştirilen W13 / D61–D65 kabulünü bekler; widget tüm mantığı izole tutularak `frontend/widgets/HehQuickSearchWidget.tsx` içine yerleştirildi ve tüm deep-link yönlendirmeleri `frontend/src/services/widgets/deepLink.ts` üzerinden izinli `heh://search?mode=voice|text` sözleşmesine bağlandı.
- **Android Fallback Kuralı (`W13` Kapısı)**: `W13 / D63` gerçek Android cihaz testinde soğuk başlatmada (`cold start` + Android 12+ trampoline kısıtları) `expo-widgets` broadcast yaklaşımı derin bağlantıyı güvenilir açamazsa, mevcut `deepLink.ts` ve `app/search.tsx` sözleşmesi bozulmadan Android için ince bir yerel Expo Config Plugin + Kotlin `GlanceAppWidget` (`actionStartActivity(Intent.ACTION_VIEW, Uri.parse("heh://search?mode=..."))`) adaptörüne geçilecektir.

## Olumlu ve Olumsuz Sonuçlar

- **Olumlu**: Tek TypeScript/Expo UI katmanında hızlı iOS WidgetKit desteği, temiz deep-link izolasyonu, erken tespit edilen Android soğuk-başlatma riski ve hazır fallback planı.
- **Olumsuz**: Windows geliştirme ortamında iOS/Android dev build donanım testi henüz koşulamadığı için fiziksel cihaz doğrulaması `VERIFY_REQUIRED` durumundadır.

## Ölçülecek Risk / Kanıt ve Geri Alma

- **Kanıt**: `npx expo config --type introspect` eklenti çözünürlüğü, `widgetDeepLink.test.ts` birim testleri, W13 gerçek iOS/Android soğuk/sıcak açılış matrisi.
- **Geri alma**: `app.config.ts` içindeki `expo-widgets` yapılandırması `enableAndroid: false` yapılıp Android için özel Glance config plugin'e izole biçimde geçilebilir.

## İlgili Belgeler

- [HEH_MASTER_PLAN_V2_NLP.txt](../../HEH_MASTER_PLAN_V2_NLP.txt) (W1 / D04, W13 / D61–D65)
- [d04-native-feasibility.md](../quality/d04-native-feasibility.md)
