# W13 / D61 — Widget bağlantı sözleşmesi

30.11.2026. Sözleşme yazılımı tamam; native cihaz kabulü `VERIFY_REQUIRED`.

| Giriş | Hedef | Yan etki |
| --- | --- | --- |
| `heh://search?mode=voice` | Sesli arama, boş/idle oturum | Mikrofon/izin isteği otomatik başlamaz |
| `heh://search?mode=text` | Boş yazılı arama | Sorgu gönderilmez |
| `heh:///search?mode=voice` veya `text` | Aynı hedef; eski triple-slash uyumu | Aynı kurallar |
| `/search?mode=voice` veya `text` | Expo'nun göreli native path biçimi | Aynı doğrulamadan geçer |
| Eksik/geçersiz giriş | `/` ana ekran | Kayıt, replay veya API çağrısı başlatmaz |

Yalnız yukarıdaki canonical URI biçimleri kabul edilir. En çok 256 karakter;
duplicate/encoded parametre, farklı scheme/host/path, fragment, port, credentials,
boşluk, kontrol karakteri ve backslash reddedilir. Harici `q`, `replayId` ve
`widgetLaunch` hiçbir zaman komut sayılmaz. İç navigasyonun geçmiş/q sözleşmesi
bu dış güven sınırından ayrıdır; geçmiş replay regresyon testi korunur.

`app/+native-intent.ts`, Expo Router'ın initial ve sonraki native URL olaylarında
aynı parser'ı çağırır. Geçerli girişe yalnız process içi artan `widgetLaunch`
eklenir; `/search` alt ağacı bu anahtarla yenilenir. Aynı moda tekrar dokunmak
eski taslak, sonuç, mikrofon ve bekleyen parse isteğini yeniden kullanmaz.
Eski API yanıtı yeni oturuma yazılamaz. Widget tıklaması yalnızca ekranı açar;
mikrofon için uygulama ön plandayken ayrıca kullanıcı dokunuşu gerekir.

Yeni oturum işi JS bağlamı kurulunca işlenir; install-referrer/deferred-install
servisi veya uygulama yüklenmeden önce bağlantı saklama eklenmedi. Widget zaten
kurulu uygulamanın extension/provider'ıdır. Cold/warm OS teslimatı cihazda doğrulanır.
Web normal iç rotalarını kullanır; native-intent bir web güvenlik duvarı değildir.

Kaynak: [Expo Router native intent](https://docs.expo.dev/router/advanced/native-intent/).
Kontroller: `widgetDeepLink`, `w13WidgetRouting`, `w13WidgetLifecycle` testleri.
