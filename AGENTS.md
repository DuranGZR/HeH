# HEH çalışma kuralları

- Kodlamadan önce `HEH_MASTER_PLAN_V2_NLP.txt` içindeki güncel durum ve ilgili adımın kabul koşullarını oku.
- Kullanıcının 29.11.2026 kararıyla eski W1–W18 / D01–D90 planı yeniden yürürlüktedir; S00–S12 planı iptal edilmiştir. İşleri W/D adımlarıyla takip et. M1/DistilBERTurk eğitimi ve BERTurk referans karşılaştırması kapsamda kalır.
- Eski `docs/archive/` planı ve tarihli raporlar güncel yetki veya tamamlanma kanıtı değildir.
- Kullanıcının açık görevi önceliklidir. Görevin kapsamındaki ilişkili düzeltmeleri tamamla; yeni aşamalar ekleme.
- Yazılım testi, veri bütünlüğü ve ürün/cihaz kabulünü ayrı raporla. Donanım yoksa `VERIFY_REQUIRED` kalır.
- Türkçe fiyat/NOT/OR anlamını değiştirme; çözümlenemeyen koşulları gizleme; doğrulanmamış provider filtresi üretme.
- Etiket düzeltmelerini gerekçelendir ve önceki sürümü koru. Parser çıktısını doğru etiket yerine koyma.
- Değişen çağıranları, kontratı, ilgili testleri ve belgeleri birlikte güncelle; en küçük tam çözümü seç.
- Kalite komutları ve sıradaki iş ana plandadır. Geçmeyen gate'i tamamlandı diye işaretleme.
- PostgreSQL migration testleri yalnız bu iş için ayrılmış silinebilir DB'de çalıştırılır.
- Açık talimat olmadan commit/push/merge/deploy/yayın yapma. `.env`, ham kullanıcı/ses verisi ve sırları Git'e koyma.
