# D28 — Android Speech Recognition (`SpeechRecognizer`) Cihaz & Davranış Matrisi

- **Tarih:** `2026-11-25`
- **Hedef Dil:** `tr-TR`
- **Konfigürasyon Durumu:** Kod, Android `RECORD_AUDIO` + `<queries>` (`com.google.android.googlequicksearchbox`, `com.google.android.as`, `com.google.android.tts`), servis keşfi, sayısal `SpeechRecognizer` hata eşlemesi, offline düşüş ve Jest testleri **PASS**.
- **Fiziksel Android Cihaz Durumu:** **`VERIFY_REQUIRED`** (Mevcut Windows ortamında `adb` veya bağlı Android donanımı bulunmadığından canlı cihaz doğrulaması EAS Development Build üzerinde yapılacaktır).

## 1. Android Özel Davranışlar ve Uygulanan Kontroller

| Android Kısıtı / Senaryo | Android `SpeechRecognizer` Gerçeği | HEH D28 Uygulaması | Durum |
| :--- | :--- | :--- | :--- |
| **Android 11+ (`<queries>`) Görünürlüğü** | API 30+ üzerinde `queries` bildirimi yoksa sistem konuşma servisleri görünmez. | [`app.config.ts`](../../frontend/app.config.ts) plugin listesinde `googlequicksearchbox`, `com.google.android.as` ve `com.google.android.tts` tanımlı (`expo config` doğrulandı). | **PASS** (Config) |
| **Sağlayıcı Servis Keşfi** | Samsung (`bixby`), Google (`as`/`tts`/`quicksearchbox`) veya GMS-siz cihazlarda davranış değişir; bazı ROM'lar servis yokken `true` döner. | [`ExpoSpeechRecognitionAdapter`](../../frontend/src/services/speech/expoSpeechAdapter.ts) önce `com.google.android.as` / Google paketlerini seçer; `services.length === 0 && defaultPackage === ""` ise `isAvailable() === false` döndürerek `VoiceEntry` üzerinde anında `"Yazarak Devam Et"` fallback'i sunar. | **PASS** (Otomatik Test) |
| **Arama Odaklı Tanıma (`web_search`)** | Varsayılan serbest dikte yerine arama terimlerine ağırlık verir. | `androidIntentOptions: { EXTRA_LANGUAGE_MODEL: "web_search" }` ile başlatılır. | **PASS** (Adapter Testi) |
| **Çevrimdışı / Zayıf Ağ Davranışı** | Çevrimdışı tanıma yalnızca `installedLocales` (`com.google.android.as`, API 33+) yüklüyse çalışır; yoksa `ERROR_NETWORK` (`2`), `ERROR_SERVER` (`4`), `ERROR_LANGUAGE_UNAVAILABLE` (`13`) gelir. | Hem `checkLocaleSupport("tr-TR")` ile `installedOffline` kontrolü hem `mapAndroidNumericErrorCode` ile ağ/dil hatalarının Türkçe kurtarma mesajına + `"Yazarak Devam Et"` akışına düşmesi sağlandı. | **PASS** (Otomatik Test) |
| **Bas-Konuş / Sıfır Arka Plan Kayıt** | Kullanıcı mikrofona dokunmadan asla `RECORD_AUDIO` dinlemesi başlamamalıdır (`US-01`, `AT-19`). | `VoiceEntry` açılışta `startCount === 0`; `"background"`/`"inactive"` geçişinde `abortListening()` + zamanlayıcı/listener temizliği zorunludur. | **PASS** (Otomatik Test) |

## 2. Fiziksel Android Üzerinde Çalıştırılacak DoD Kontrol Listesi (`VERIFY_REQUIRED`)

> Komut: `eas build --profile development --platform android`

- [ ] `VERIFY_REQUIRED`: Fiziksel Android cihazda (Pixel / Samsung / Xiaomi vb., Android 12–15) Google Speech Services (`com.google.android.as`) üzerinden `"2000 üstü 42 numara spor ayakkabı"` ve `"3000 altı siyah M erkek mont"` `tr-TR` happy akışı testi.
- [ ] `VERIFY_REQUIRED`: Uçak modunda / internetsiz ortamda (`tr-TR` offline paketi yüklüyken vs yüklü değilken) davranış, ağ hatası mesajı ve `"Yazarak Devam Et"` geçişinin doğrulanması.
- [ ] `VERIFY_REQUIRED`: `RECORD_AUDIO` "Yalnızca bu seferlik", "İzin verme" ve kalıcı "Bir daha sorma" reddi durumlarında ayarlara yönlendirme ve geri dönüş kontrolü.
- [ ] `VERIFY_REQUIRED`: Aktif dinleme sırasında Recents / Home tuşu ve ekran kilidi sonrası mikrofon göstergesinin (yeşil gizlilik noktası) anında söndüğünün doğrulanması (`AT-19`) + Android ASR hatalarının `D29` envanterine eklenmesi.
