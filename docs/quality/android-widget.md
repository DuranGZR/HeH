# W13 / D63 — Android widget

30.11.2026. **CNG üretimi, gerçek SDK resource link ve Java provider derlemesi PASS.**
Tam uygulama APK'sı kurulmadı; launcher/cold-start cihaz kabulü `VERIFY_REQUIRED`.

Android, `plugins/withHehAndroidWidgets.cjs` ile iki yerel provider alır:
`HehSmallWidgetProvider` ve `HehMediumWidgetProvider`. İkisinde de iki eylem vardır;
küçükte dikey, ortada yatay. Küçüğün minimum yüksekliği 140dp; launcher'ın hücre
ölçüsüne bağlı gerçek kapladığı alan değişebilir. Her eylem en az 48dp yüksek,
metinler sp, açık/koyu renk kaynakları ayrı ve widget yeniden boyutlandırılabilir.

Kurulu expo-widgets 58.0.30 Android etkileşimi `actionSendBroadcast` kullanır.
Bu yüzden expo-widgets'in Android yolu kapalı tutulur, yerleşik RemoteViews ve
AppWidgetProvider kullanılır. Yeni Gradle/Glance bağımlılığı gerekmez. Her tıklama
immutable, açık MainActivity component'li `PendingIntent.getActivity` ile doğrudan
uygulamayı açar; voice/text data URI ve request code'ları ayrıdır. Receiver
`exported=false`; widget kendi içinde JS, ses, ağ veya kullanıcı verisi çalıştırmaz.
Periyodik update yoktur (`updatePeriodMillis=0`). Update/options/configuration ve
package-replaced olaylarında görünüm yeniden kurulur; kullanıcı dokunuşu olmadan
activity başlatılmaz. Android host teslimatı ve reboot davranışı cihazda sınanır.

CNG yalnız kendine ait önekli kaynakları üretir; mevcut manifest receiver'larını
korur. Gerçek Expo mod zinciriyle iki kez üretim, farklı package/launcher activity
ve idempotence testi PASS. Yerel Android 36 SDK arşivleri Google repository
checksum'larıyla doğrulandı; aapt2 compile/link ve javac gerçek üretilmiş provider
kaynaklarını derledi. Bu, React Native uygulamasının tam Gradle APK build'i değildir.

Tekrar (`frontend/`): `pnpm exec expo prebuild --platform android --no-install`,
ardından gerçek `ANDROID_HOME` ile `node scripts/verify-native-widgets.cjs`.
Build sonrası `pnpm exec expo run:android` kullanılabilir; cihaz işlemi bu görevde yapılmadı.
Üretilmiş `android/` Git dışıdır; asıl kaynak `widgets/android/` ve config plugin'dir.

Kaynaklar: [Android widget](https://developer.android.com/develop/ui/views/appwidgets),
[update davranışı](https://developer.android.com/develop/ui/views/appwidgets/advanced),
[RemoteViews tıklamaları](https://developer.android.com/reference/android/widget/RemoteViews).
