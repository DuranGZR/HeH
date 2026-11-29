# D04 — Mobil Native Fizibilite Raporu (Expo SDK 58 + Widget + STT)

- **Tarih:** 2026-11-24
- **Ortam:** Windows 11 geliştirme makinesi (Node `22.20.0`, `pnpm 12.10.1`, Expo SDK `~58.0.26`, React Native `0.88.1`)
- **Durum:** Kod, config plugin'ler, `eas.json` ve birim testler hazır ve yeşil; **fiziksel iOS/Android donanım testleri `VERIFY_REQUIRED`**.

## Paket Uyumluluk Matrisi (Doğrulanan Sürümler)

| Bileşen | Paket / Sürüm | Hedef Amaç | Expo Go | Development Build (`eas.json`) |
| :--- | :--- | :--- | :---: | :---: |
| **Çekirdek Mobil** | `expo ~58.0.26`, `react-native 0.88.1`, `expo-router ~58.0.32` | Tek odaklı yönlendirme ve `heh://search` deep-link | Destekli (widgets/STT hariç) | Zorunlu |
| **Dev Client** | `expo-dev-client ~58.0.21` | Native modüllü yerel geliştirme | Yok | Zorunlu |
| **Ana Ekran Widget'ı** | `expo-widgets ~58.0.29` + `@expo/ui ~58.0.29` | iOS WidgetKit (`widgetURL`, `Link`) + Android Glance deneysel | **Çalışmaz** | Zorunlu |
| **Türkçe STT** | `expo-speech-recognition ~58.0.1` | `SFSpeechRecognizer` (iOS) + `SpeechRecognizer` (Android), `tr-TR` | **Çalışmaz** | Zorunlu |

## Platform Farkları ve Tespit Edilen Riskler

| Konu | iOS Davranışı (`expo-widgets` / STT) | Android Davranışı (`expo-widgets` / STT) | Önlem / Fallback |
| :--- | :--- | :--- | :--- |
| **Widget Deep Link** | `@expo/ui/swift-ui` `widgetURL` + `Link` ile `heh://search?mode=voice\|text` doğrudan desteklenir (`ADR-0002`). | `expo-widgets@58.0.29` `enableAndroid: true` gerekir; ancak etkileşimler şu an `actionSendBroadcast` üzerinden gider, `cold start` `ACTION_VIEW` yerleşik değildir. | W13'te gerçek Android testinde soğuk başlatma başarısız olursa `ADR-0002` uyarınca ince Kotlin `GlanceAppWidget` (`actionStartActivity`) plugin'ine geçilir. |
| **Widget İzolasyonu** | `'widget'` direktifi ayrı `WidgetsJSRuntime`'da çalışır; React hook/fetch kullanılamaz. | Aynı izole JS çalışma zamanı (`PeekEmittableAppWidget`). | Widget içinde iş mantığı ve ses kaydı sıfır; sadece deep-link tetikler. |
| **STT İzinleri** | `NSMicrophoneUsageDescription` + `NSSpeechRecognitionUsageDescription` Türkçe metinle config plugin'de ayarlı. | `RECORD_AUDIO` + `<queries>` (`googlequicksearchbox` ve `com.google.android.as`) config plugin'de ayarlı. | İzin reddi veya servis yokluğunda `SpeechSessionController` `"Mikrofon kapalı. Yazarak devam edebilirsin."` mesajıyla yazılı akışa yönlendirir. |
| **Arka Plan Ses** | Telefon çağrısı / arka plan geçişinde `interrupted` + `abort()`. | `AppState` arka plana geçince `abortListening()`. | `handleAppBackground()` her iki platformda mikrofonu derhâl kapatır (`AT-19`). |

## Fiziksel Cihaz Doğrulama Listesi (`VERIFY_REQUIRED`)

- [ ] `VERIFY_REQUIRED` (`W6 / D27`): Fiziksel iPhone üzerinde `eas build --profile development --platform ios` ile `tr-TR` STT, izin reddi ve telefon çağrısı kesintisi smoke testi.
- [ ] `VERIFY_REQUIRED` (`W6 / D28`): Fiziksel Android cihazda `eas build --profile development --platform android` ile `com.google.android.as` / `googlequicksearchbox` üzerinden `tr-TR` STT smoke testi.
- [ ] `VERIFY_REQUIRED` (`W13 / D62–D63`): Fiziksel iOS + Android ana ekranlarına `HehQuickSearch` widget eklenip `cold start` `heh://search?mode=voice|text` deep-link testi.
