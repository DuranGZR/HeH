# HEH Veri Kullanımı, Gizlilik (KVKK) ve Etik NLP Politikası (`D14`)

- **Tarih:** 2026-11-25 (W3 / D14)
- **Durum:** Enforced Baseline (W3 Gate Öncesi Zorunlu Politika)

---

## 1. Temel İlke: Sıfır Varsayılan Ham Sorgu Depolama

1. Misafir arama çekirdeği (`/api/v1/search/parse`, `/search/resolve`, `/search/capabilities`) **Zero-DB** çalışır; sunucu veritabanına arama metni yazılmaz.
2. Backend yapılandırılmış JSON logları (`JsonRedactingFormatter`) yalnızca `request_id`, HTTP metodu, yol, durum kodu ve ms gecikmesini kaydeder. `text`, `query`, `raw_query`, `transcript`, `password`, `token`, `email` ve PostgreSQL DSN dizgeleri maskelenir (`test_search_d10.py` ile otomatik kilitli).
3. Mikrofon ham sesi uygulamanın kendi sunucularına aktarılmaz ve kalıcı depolanmaz; cihaz OS STT servisinden gelen nihai metin yalnız kullanıcının isteği süresince işlenir.

---

## 2. Eğitim Verisi Kaynak ve Lisans Sınırları

| Veri Kaynağı | Eğitim/Eval İçin Uygun mu? | Şart ve Gerekçe |
| :--- | :---: | :--- |
| Geliştirici tarafından sıfırdan tasarlanan sentetik/altın Türkçe sorgular | **EVET** | Telifsiz, PII içermez, satır bazlı provenance ile depolanır. |
| Açık rıza + PII taramasından geçmiş ve geliştirici test cihazlarından toplanmış ASR hata gözlemleri (`W6`) | **EVET (KOŞULLU)** | Ham ses saklanmaz; yalnız transkriptten kişi adı/telefon/adres/e-posta ayıklanmış varyantlar alınır. |
| Canlı misafir kullanıcı aramalarının izinsiz otomatik dataset'e eklenmesi | **HAYIR (YASAK)** | KVKK açık rıza ihlali; varsayılan toplama kesinlikle kapalıdır. |
| Trendyol / üçüncü taraf e-ticaret sitelerinden kazınan ürün katalogları, görseller veya kullanıcı yorumları | **HAYIR (YASAK)** | Kazıma/bot politikasına ve fikrî haklara aykırıdır; yalnızca genel marka/kategori adları sözlükte kullanılır. |
| Üçüncü taraf ticari LLM çıktılarının lisanssız doğrudan kopyalanması | **HAYIR** | Veri ve ağırlık lisansları `model-card` / `dataset-card` üzerinde temiz doğrulanmalıdır. |

---

## 3. Kullanıcı Hakları, Hesap Geçmişi ve Silme Garantisi (`W14` Ön Şartı)

- `saved_searches` tablosu yalnız giriş yapmış kullanıcının açık kaydetme isteğiyle (`history_sync_enabled`) doldurulur; satır sahipliği `user_id` üzerinden sunucuda zorlanır (`test_migration.py`).
- Kullanıcı tekil/toplu geçmiş silme (`DELETE /history`) ve tam hesap silme (`privacy_deletion_requests` takip tablosu) hakkına sahiptir; yedek saklama süresi ve istisnalar mağaza sürümü öncesi KVKK aydınlatma metninde şeffaf yayınlanacaktır.
- Reklam kimliği, konum, rehber veya fotoğraf izni istenmez; anonim `redirect_events` tablosunda kullanıcı kimliği veya tam sorgu bulunmaz.
