# D48 — güven, inceleme ve çekimserlik politikası

29.11.2026. Kapsam çevrimdışı mention değerlendirmesidir. API rules-only kalır;
politika aktif ML filtresi veya kullanıcıya güven yüzdesi üretmez.

## Neyin olasılığı ölçülüyor?

Skor, modelin her tokenizer kelimesinin ilk parçasında seçtiği etiket
olasılıklarının entity boyunca minimumudur. Kalibrasyon hedefi **alan + tam
normalize karakter span'ının insan etiketiyle eşleşmesi**dir. Canonical değer,
kutup, mantıksal kapsam veya provider'ın filtre uygulama başarısı değildir.

İnsan anotasyonundaki alan korunur; yüzeye yalnız deterministik normalizasyon
uygulanır. Normalize metinde tek, kelime sınırıyla eşleşen bir konum bulunamazsa
veya gold span'lar kesişirse sorgu kalibrasyon etiketlemesinden çıkarılır. M0'ın
entity kararları veya model tahmini gold etikete kopyalanmaz. Anotasyon kaynakları
ve 437/94/94 üyelikler değiştirilmez. Etiketi çözümlenemeyen kayıt yanlış sayılmaz.

Bu yöntem tekil normalize yüzey ankrajıdır; genel amaçlı bir raw→normalized
offset haritası değildir. Eksik gold etiket, span standardı ve bağlam dönüşümü
sonucu etkileyebilir. Tam span eşleşmemesi her önerinin semantik olarak anlamsız
olduğunu kanıtlamaz. Yeni bir etikete model çıktısıyla karar verilmez.

## Fit, seçim ve ölçüm

- Encoder yeniden eğitilmez. Sigmoid, raw skorun `[1e-6, 1-1e-6]` aralığına
  kırpılmış logit'i üzerine tek değişkenli LogisticRegression ile fit edilir.
  C=1, seed=42, max_iter=1000; class balancing veya parametre taraması yoktur.
- Yalnız dev kullanılır. `sha256('42:' + template_family)` paritesiyle dev
  grupları fit ve seçim olarak ayrılır; aynı şablon grubu iki tarafa giremez.
  Train yalnız raporlanır; test ne fit ne eşik seçiminde kullanılır.
- Fit için en az 10 doğru ve 10 yanlış etiket gerekir. Negatif eğimli veya
  yetersiz destekli fit kullanılmaz. Ayrı seçim grubunda hem Brier hem ECE ham
  skordan kötü olmamalıdır; aksi halde kalibrasyon etkinleştirilmez.
- ECE, 10 eşit genişlikli bin'de ağırlıklı mutlak ortalama skor/doğruluk farkıdır.
  0 ilk, 1 son bin'e dahildir. Brier, binary tam-span doğruluğu için ortalama
  karesel hatadır; tek başına saf bir kalibrasyon ölçüsü olarak yorumlanmaz.
- Yalnız kuralların kapsamadığı, yapısal olarak geçerli ve güvenli bağlamdaki
  yeni adaylarda alan bazlı eşik seçilir. En az 20 kabul / 5 şablon grubu,
  precision ≥0.95 ve %95 Wilson alt sınırı ≥0.80 gerekir. Uygun eşik yoksa null
  kalır. Bu Wilson değeri kullanıcıya gösterilecek güven yüzdesi değildir.

Encoder'ın W9 epoch seçimi aynı dev kümesini daha önce kullanmıştır. Grup ayrımı
bu tarihçeyi silmez; tüm sonuçlar geliştirme kanıtıdır, bağımsız kalibrasyon veya
gerçek cihaz kabulü değildir. Mevcut veride bu kabul koşulları sağlanmamıştır.

## Karar sırası

`apply_confidence_policy` yalnız `field/start/end/action/reason` döndürür.
Sayısal güven, raw_score veya yüzde DTO'da yoktur. Hiçbir durumda fiyat, NOT/OR,
kategori, OOD, uyarı veya unparsed düğümü değiştirilmez.

1. Kuralın kapsadığı mention: `abstain` — yeni öneri yapılmaz.
2. Checkpoint uyuşmazlığı, geçersiz BIO/sınır, sayı/birim çakışması veya aday
   kesişmesi: `manual_review`; yüksek skor bu kapıyı aşamaz.
3. Kural çelişkisi/belirsizliği, OOD, abstain veya NOT/OR grubu: `manual_review`.
4. Kalibrasyon veya alan eşiği onaylı değilse: `manual_review`.
5. Onaylı eşik altında: `abstain`; üstünde: `review_required`.

`review_required` bile otomatik koşul ekleme yetkisi vermez. Bunlar çevrimdışı
inceleme durumlarıdır; uygulamaya yeni bir onay ekranı eklenmemiştir. Üretim
yükleyicisinde model/manifest/score-definition/revision doğrulaması ve W11 kabulü
ayrıca gerekir. Replay aracı mevcut corpus manifest'ini ve tam kayıt üyeliğini
kontrol eder. Kalibrasyon artifact'i otomatik filtre, semantik eşleme veya güven
yüzdesi bayrağını açmaya izin vermez.

## Güncel karar

Sigmoid fit edildi fakat ayrı dev grubunda Brier kötüleştiği için reddedildi.
Yeni adayların alan bazlı desteği de yetersizdir. Tüm eşikler null, kalibrasyon,
semantik tamamlama, otomatik koşul ve yüzde gösterimi kapalıdır.

[Dondurulmuş deney politikası](confidence-policy.v1.json) ·
[Ölçüm ve sınırlar](../quality/w10-d48-calibration.md).

Kaynak: [scikit-learn olasılık kalibrasyonu](https://scikit-learn.org/stable/modules/calibration.html).
