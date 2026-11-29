# D27 — iOS Speech Recognition (`SFSpeechRecognizer`) Cihaz & Davranış Matrisi

- **Tarih:** `2026-11-25`
- **Hedef Dil:** `tr-TR` (`tr_TR` OS döndürümleri normalleştirilir)
- **Konfigürasyon Durumu:** Kod, iOS `Info.plist` izin metinleri, adaptör ayarları (`iosTaskHint: "search"`), kalıcı red (`canAskAgain: false`) fallback akışı ve otomatik Jest testleri **PASS**.
- **Fiziksel iOS Cihaz Durumu:** **`VERIFY_REQUIRED`** (Windows çalışma ortamında macOS / Xcode / fiziksel iPhone bulunmadığından gerçek donanım doğrulaması EAS Development Build üzerinde yapılacaktır).

## 1. iOS Özel Davranışlar ve Uygulanan Kontroller

| iOS Kısıtı / Senaryo | Apple `SFSpeechRecognizer` Gerçeği | HEH D27 Uygulaması | Durum |
| :--- | :--- | :--- | :--- |
| **İzin Açıklamaları (`Info.plist`)** | `NSMicrophoneUsageDescription` ve `NSSpeechRecognitionUsageDescription` zorunludur. | [`app.config.ts`](../../frontend/app.config.ts) plugin ayarlarında Türkçe açıklamalar tanımlı (`expo config` doğrulandı). | **PASS** (Config) |
| **İlk Red Sonrası Kilit** | iOS'ta kullanıcı bir kez reddettikten sonra sistem diyalogu tekrar açılmaz (`canAskAgain: false`). | `SpeechSessionController` tekrar OS diyalogu spamlamaz; [`VoiceEntry`](../../frontend/src/features/search/components/VoiceEntry.tsx) `"Ayarları Aç"` + `"Yazarak Devam Et"` sunar ve ayar dönüşünde `AppState === "active"` olunca kilidi pasif açar. | **PASS** (Otomatik Test) |
| **Ebeveyn Kısıtı (`restricted`)** | Ekran Süresi / MDM kısıtlıysa izin istenemez. | `ExpoSpeechRecognitionAdapter` `restricted: true` durumunu `SERVICE_UNAVAILABLE` (`"Bu cihazda sesli arama kullanılamıyor."`) olarak eşler. | **PASS** (Adapter Testi) |
| **Arama Odaklı Tanıma İpucu** | Varsayılan `"unspecified"` dikteye göre optimize olur; kısa ürün aramasında `"search"` önerilir. | `iosTaskHint: "search"` + `TR_COMMERCE_CONTEXTUAL_STRINGS` (`Trendyol`, `Sony`, `JBL`, `erkek mont` vb.) ile başlatılır. | **PASS** (Adapter Testi) |
| **Telefon Çağrısı / Siri / Arka Plan** | `AVAudioSession` kesilince `"interrupted"` veya `"audio-capture"` gelir; arka planda kayıt yasaktır (`AT-19`). | Her iki hata kodu `INTERRUPTED` mesajına düşürülür; `AppState` `"inactive"`/`"background"` olduğunda anında `abortListening()` çağrılır. | **PASS** (Otomatik Test) |
| **Siri / Dikte Kapalıysa** | `isRecognitionAvailable()` veya `start()` `"service-not-allowed"` döner. | `SERVICE_UNAVAILABLE` mesajı + anında `"Yazarak Devam Et"` butonu gösterilir. | **PASS** (Otomatik Test) |

## 2. Fiziksel iPhone Üzerinde Çalıştırılacak DoD Kontrol Listesi (`VERIFY_REQUIRED`)

> Komut: `eas build --profile development --platform ios`

- [ ] `VERIFY_REQUIRED`: Fiziksel iPhone (iOS 17+/18+) üzerinde `"3000 altı siyah M erkek mont"` ve `"Sony veya JBL bluetooth kulaklık"` cümlelerinin `tr-TR` doğruluk ve kısmi->final akışı testi.
- [ ] `VERIFY_REQUIRED`: İlk izin reddinden sonra `"Ayarları Aç"` -> iOS Ayarlar'dan Mikrofon + Konuşma Tanıma açma -> uygulamaya dönüşte otomatik kayıt başlamadan butonun açıldığının doğrulanması.
- [ ] `VERIFY_REQUIRED`: Aktif dinleme sırasında telefon çağrısı / Control Center / Home tuşu (`inactive` / `background`) ile kaydın anında durduğunun doğrulanması.
- [ ] `VERIFY_REQUIRED`: Kulaklık (AirPods/Bluetooth) takıp çıkarırken `AVAudioSession` rota değişimi kesintisizliğinin gözlenmesi ve çıkan iOS ASR bozulmalarının `D29` günlüğüne eklenmesi.
