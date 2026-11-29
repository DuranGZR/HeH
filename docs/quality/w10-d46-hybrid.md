# W10 / D46 — kural kilitli aday grafiği

29.11.2026: D46 aday-grafik ve veri bütünlüğü kabulü PASS. W10 haftası, aktif M3
filtreleri veya API serving tamamlandı anlamına gelmez. D47–D50 açıktır.

`constraint_builder.py` mevcut normalize → sayı/birim → sözlük → mantık hattını
kullanır. Çıktı iki bölümden oluşur: değiştirilemez `LogicAssemblyResult` ve
`ml_candidate` kökenli bağlanmamış alan adayları. Yalnız kuralların düğümleri
Boolean kenarlara sahiptir. Adaylardan pozitif/negatif kutup, zorunluluk,
canonical değer veya provider filtresi türetilmez. Fiyat, NOT/OR, kategori,
belirsizlik, OOD, uyarılar ve çözümlenemeyen metin aynen korunur.

Bu ayrım D48 güven/kapsam politikası kurulmadan ham softmax skoruyla yeni bir
koşul eklenmesini önler. `review_required` burada çevrimdışı inceleme durumudur;
uygulamada gösterilen yeni bir ekran, onaylanmış filtre veya güven yüzdesi değildir.

## Girdi ve ret kuralları

- Model girdisi ara normalizer metni değil **AST'nin tam `normalized_query`**
  değeridir. Virgül/kesme işareti/ASR dönüşümlerinden sonra ham offset taşınmaz.
  Sorgu, coordinate space, codepoint konumu ve yüzey uyuşmazlığı açık hatadır.
- Sekiz slot alanı kabul edilir; fiyat/birim/provider/sıralama alanları ve modelin
  operator/polarity/value/canonical/provider ID göndermesi şema tarafından reddedilir.
- Ham olasılık sonlu ve [0,1] aralığında olmalıdır; skor filtre yetkisi kazandırmaz.
- Sayı/fiyat/birim ile kesişen veya salt sayısal adaylar ayrılır; mevcut sözlük
  mention'ları önceliklidir. Kelimenin içini kesen sınırlar reddedilir.
- Tekrarlı veya kesişen model adayları geliş sırasından bağımsız ayrılır.
- Orphan-I BIO geçişi içeren sorgunun tüm model adayları `invalid_bio` olarak
  ayrılır; mevcut kural grafiği ve çözümlenemeyen koşulları silinmez.

## Gerçek checkpoint ile ölçüm

W9 Distil checkpoint SHA-256:
`92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69`.
Checkpoint hash'i registry ile; kategori/BIO etiketleri ve revision metadata'sı
eğitim sözleşmesiyle doğrulanır. Tokenizer ve config sabit model commit'inin yerel
Hugging Face cache'inden alınır (`local_files_only=True`, remote code kapalı).
CPU inference gold span veya gold etiket almaz; uzun dizi kesilmez.

| Denetim | Ölçülen |
| --- | ---: |
| Sorgu / aynı kalan tüm kural grafikleri | 625 / 625 |
| Mevcut kuralla örtüşen model mention'ı | 1.750 |
| Sayısal/birim/fiyat veya salt sayısal ret | 140 |
| Geçersiz BIO yüzünden ayrılan mention | 76 |
| Orphan-I geçişi / etkilenen sorgu | 16 / 16 |
| İnceleme adayı / bunları içeren sorgu | 29 / 28 |

Toplam 1.995 model mention'ı değerlendirildi. Aktif ML koşulu eklenmedi.
Bu denetim fiyat aralığı/kutup/Boolean yapının değişmediğini kanıtlar; 29 adayın
doğru olduğunu veya M3'ün kaliteyi artırdığını kanıtlamaz. W9 ham metinle eğitildi;
burada normalize metin kullanıldığı için W9 F1 skoru M3 skoru diye taşınamaz.
Karşılaştırma/kalibrasyon ve ablation D48–D49'da ayrıca ölçülmelidir.

[Kayıt bazlı JSON kanıtı](w10-d46-hybrid.json) manifest, checkpoint, tahmin dosyası
ve hazırlık/hizalama kodunun hash'lerini içerir; ham sorgu ve ağırlık içermez.
Girdi ve tahminler `ml/artifacts/d46-*` altında Git dışında kalır.

## Kontroller ve sıradaki iş

- Backend Ruff format/lint, mypy, 215 test PASS; OpenAPI/TypeScript parity PASS.
- ML Ruff format/lint, 37 test PASS. Küçük yerel tokenizer testi gold olmadan
  subword yüzey/offset/olasılık çıkarımını, taşmayı ve nonfinite çıktıyı doğrular.
- Backend testleri NOT/OR, fiyat çelişkisi/yaklaşık sınır, OOD, sahte canonical
  değer/provider, yanlış kaynak metin, kural çakışması, sırasız/tekrarlı aday ve
  BIO karantinasını kapsar. Export/replay üyelik ve kayıtlı checkpoint'i kontrol eder.
- Split üyeliği ve veri kaynakları değişmedi; split kontrolü PASS (437/94/94).
- Frontend ve canlı API akışı değiştirilmedi; frontend testleri bu adımda tekrarlanmadı.
  Uzak CI, PostgreSQL ve gerçek telefon testleri bu adımda çalıştırılmadı.

Sonraki iş D47 semantik özellik aday eşleme deneyidir. D48 güven/çekimserlik ve
D49 ONNX/ablation olmadan yeni ML koşulları etkinleştirilmez; W11 serving ayrı
kabul ister. Gerçek cihaz ve bağımsız NLP kabulü VERIFY_REQUIRED olarak kalır.
