# ADR-0003: Türkçe Konuşma Tanıma (`expo-speech-recognition`) ve İzin Modeli

- **Tarih**: 2026-11-24
- **Durum**: Accepted (Fiziksel Cihaz Doğrulaması: `VERIFY_REQUIRED`)

## Bağlam ve Gerçek Problemler

HEH sesli aramayı temel giriş yolu olarak sunar; ancak mikrofona asla kullanıcı açık eylemi olmadan erişilmemeli, iki eşzamanlı STT oturumu açılmamalı, uygulama arka plana geçince mikrofon derhâl kapanmalı (`AT-19` / `T-11`) ve izin reddinde veya konuşma servisi olmayan cihazlarda kullanıcı zorlanmadan yazıyla aramaya devam edebilmelidir.

## Kısıtlar ve Alternatifler

1. **Ham Ses Kaydı + Sunucuda Whisper/STT Çalıştırmak**: Hem ses verisi taşıma/saklama KVKK yükü hem sunucu GPU maliyeti hem ekstra ağ gecikmesi doğurur; Master Plan gereği OS yerel STT tercih edilir.
2. **Eski `@react-native-voice/voice`**: Expo SDK 58 + React Native 0.88 + New Architecture uyumu ve config plugin bakımı güncel değildir.
3. **`expo-speech-recognition` (`~58.0.1`)**:
   - Expo SDK 58 ile hizalı config plugin sağlar: iOS `NSMicrophoneUsageDescription` + `NSSpeechRecognitionUsageDescription` ve Android `RECORD_AUDIO` + `<queries>` (`com.google.android.googlequicksearchbox`, `com.google.android.as`) izinlerini CNG sırasında otomatik ekler.
   - `tr-TR` locale, `interimResults`, `addsPunctuation`, `contextualStrings`, `isRecognitionAvailable()` ve `abort()` API'lerini sunar; Development Build (`expo-dev-client`) gerektirir.

## Karar ve Gerekçe

- `expo-speech-recognition` (`~58.0.1`) seçildi ve doğrudan UI bileşenlerinden çağrılmak yerine **`SpeechAdapter` arayüzü ve `SpeechSessionController` durum makinesi** (`frontend/src/services/speech/`) arkasına soyutlandı.
- Durum makinesi şu kuralları deterministik olarak zorlar:
  1. Eşzamanlı ikinci başlatma `ALREADY_ACTIVE` ile reddedilir.
  2. `isAvailable() === false` durumunda `"Bu cihazda sesli arama kullanılamıyor."` mesajıyla yazılı moda düşülür.
  3. İzin reddinde `"Mikrofon kapalı. Yazarak devam edebilirsin."` mesajı gösterilir; widget `mode=voice` bile izin doğrulanmadan dinlemeyi başlatmaz.
  4. `handleAppBackground()` her aktif durumda `abortListening()` çağırarak oturumu `cancelled` durumuna geçirir.
  5. Boş final transkript `"Bir şey duyamadım. Tekrar deneyebilirsin."` olarak ele alınır.

## Olumlu ve Olumsuz Sonuçlar

- **Olumlu**: Tam test edilebilir (mock'lanabilir) saf durum makinesi, iOS/Android platform farklılıklarının tek adaptörde gizlenmesi, KVKK/App Store izin şeffaflığı.
- **Olumsuz**: Türkçe konuşma kalitesi (`tr-TR`) ve çevrimdışı paket varlığı cihazın Google/Apple konuşma servisine bağlıdır; gerçek cihaz performansı W6 (`D27–D28`) testlerinde ölçülecektir.

## Ölçülecek Risk / Kanıt ve Geri Alma

- **Kanıt**: `speechStateMachine.test.ts` + `expoSpeechAdapter.test.ts` birim testleri, `npx expo config --type introspect` izin doğrulaması, W6 gerçek iOS/Android cihaz test matrisi.
- **Geri alma**: `SpeechAdapter` arayüzü değişmeden `ExpoSpeechRecognitionAdapter` yerine farklı bir yerel STT modülü takılabilir.

## İlgili Belgeler

- [HEH_MASTER_PLAN_V2_NLP.txt](../../HEH_MASTER_PLAN_V2_NLP.txt) (W1 / D04, W6 / D26–D30)
- [d04-native-feasibility.md](../quality/d04-native-feasibility.md)
