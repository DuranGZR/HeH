# W14 / D66–D67 — Yerel geçmiş düzeltmeleri, 29.11.2026

Kaydedilmiş arama artık eski mapping sürümü gönderilmeden `/resolve` ile
güncel snapshot üzerinde çözülür. Düzenlenmiş AST korunur; 409 dahil hiçbir
hata ham sorguyu sessizce yeniden `/parse` etmez. Kayıtlı AST'de silinmiş fiyat
ve renk, ham sorguda bulunsa da geri gelmez. Eski URL saklanıp açılmaz.

Saklama politikası: en fazla 30 gün ve kullanıcının seçtiği son 20/50/100 arama.
30 gün dolduğunda kayıt silinir (sınır dahil). SQLite açılış/okuma/yazma sırasında,
web deposu açılış/okuma/yazma sırasında temizlenir. Mevcut `created_at` kullanıldığı
için yeni şema/migration gerekmez. 30 gün bu çalışma için seçilen varsayılandır;
ilk çalıştırmada daha eski kayıtların silinmesi beklenen davranıştır.

Kayıt/ayar/silme/okuma hataları kullanıcıya görünür. Başarısız ayar veya silmede
başarı mesajı verilmez. Web kota hatası yutulmaz; kalıcı yazma başarısızsa cache
yeni durumla değiştirilmez. Bozuk/okunamayan depo sessizce boş veriyle ezilmez.
Başlatma başarısızsa arama çalışmaya devam eder; yalnız bellek kullanan geçici
depo ve açık kalıcılık uyarısı kullanılır. Arama ekranı otomatik kayıt hatasını gösterir.

Regresyon: `frontend/tests/s09LocalHistoryAndSettings.test.tsx` artık güncel
mapping replay, ham sorgudan silinen kriteri getirmeme, 409 hata, 30 gün sınırı,
ayar/kayıt/silme hataları, web kota/bozuk veri ve kalıcılık kontrollerini kapsar.
Node'un gerçek SQLite motorunda migration, kayıt sınırı, opt-out, silme ve TTL
SQL'i de çalıştırılır. Bu motor testi Expo'nun native sürücüsü veya fiziksel
telefon cold-start kabulü değildir; telefon doğrulaması kullanıcının isteğiyle sonda.

Güncel kontrol: frontend `pnpm check`, 21 paket / 97 test PASS.
Commit/push/deploy yapılmadı.
