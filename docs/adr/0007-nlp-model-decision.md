# ADR-0007 — W10 model ve runtime seçimi

Tarih: 29.11.2026. Durum: **Kabul edildi — M0 kullanıcıya açık; ONNX FP32 yalnız
W11 serving/shadow geliştirme adayı.** Bu karar ML rollout veya yayın onayı değildir.

## Bağlam

Ana plan D50, kanıtlı ürün kalitesi artışı ve CPU p95 bütçe uyumu birlikte yoksa
rules-only devam edilmesini ister. W9 gerçek M1/DistilBERTurk/BERTurk eğitimi ve
W10 hibrit aday, semantik eşleme, kalibrasyon ve ONNX deneyleri tamamlandı.
[D49 ablation](../quality/nlp-ablation.md) aynı corpus/checkpoint üzerinde
kalite, eşdeğerlik, latency ve RAM'i ayırır.

M2 Distil'in geliştirme test split'inde strict slot F1'i 0,947205, kategori
macro F1'i 0,976157'dir. Bunlar aday çıkarımı ölçümleridir; fiyat, NOT/OR,
provider filtresi veya etkin constraint graph kalitesinde kazanım kanıtı değildir.
M3'te 625/625 etkin graf M0 ile aynı kaldı; 245 mention yalnız incelemeye yönlendi.
Geliştirmede görülmüş 625 sorgu ve sentetik challenge bağımsız ürün kabulü değildir.

## Karar

1. **Kullanıcıya açık parse/resolve M0 olarak kalır.** Mevcut `nlp_mode=rules`
   varsayılanı ve henüz uygulanmayan shadow/hybrid modlarını reddeden config
   doğrulaması korunur. Kategori/OOD dahil kullanıcıya açık sonuçlar ML'ye devredilmez.
2. **W11 için DistilBERTurk ONNX FP32 seçilir.** Kaynak checkpoint
   `92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69`,
   ONNX SHA256
   `85504ad5df13395beb89d998112294e17487e161e183269d3e2ae9710dd2da4e`.
   Bu, geliştirme adayının seçimidir; henüz API adapter/registry veya shadow yoktur.
   Üç başlık/etiket sırası ve tokenizer [export manifestinde](../quality/w10-d49-export.json)
   sabittir. API ortamına Torch/Transformers eklenmez.
3. **INT8 reddedilir.** Normalize sorgularda span eşleşmesi %94,56, hamda
   %97,60; her görünüm için %99,5 koşulu geçilmedi. Hız doğruluk kapısını aşmaz.
4. **FP16 yedek çevrimdışı adaydır.** Karar parity'si %100 olsa da CPU'da
   örneklenen tepe RSS'i 498,66 MB, FP32'nin 367,08 MB değerinden yüksektir.
   Normalize model p95'i 16,47 ms ile FP32'nin 16,76 ms değerine yakındır;
   tek koşumdaki küçük farkın kalıcı hız üstünlüğü olduğu iddia edilmez.
   Dosyanın daha küçük olması CPU serving tercihini değiştirmez.
5. **D47 semantik tamamlama ve D48 kalibrasyon kapalı kalır.** Güvenli semantik
   cutoff bulunmadı; sigmoid dev seçim Brier'ını 0,06568'den 0,07425'e kötüleştirdi.
   Alan eşikleri null, yüzde/güven sunumu ve otomatik ML koşulları kapalıdır.
   Quantized/ONNX skorları PyTorch kalibrasyonunu onaylanmış gibi devralamaz.

## Seçeneklerin gerekçesi

| Seçenek | Karar gerekçesi | Kapsam |
| --- | --- | --- |
| M0 | Etkin M3 kalite artışı yok; mevcut p95 6,14 ms; ek model yaşam döngüsü yok | Ürün yolu |
| M1 TF-IDF | p95 0,85 ms, 3,51 MB; slot başlığı yok, test OOD macro F1 0,777427 | Araştırma baseline |
| M2 ONNX FP32 | Ham/normalize karar parity %100; p95 17,30/16,76 ms; Torch'suz runtime | W11 adayı |
| M3 FP32 | Yerel toplam p95 22,72 ms <= 50 ms; etkin graf M0 ile aynı | İnceleme/shadow geliştirmesi |
| M2 ONNX INT8 | Daha hızlı/küçük; parity FAIL ve yeni OOD/span farkları | Reddedildi |
| M2 ONNX FP16 | Parity PASS; CPU RAM maliyeti daha yüksek | Yedek çevrimdışı deney |
| BERTurk | W9 aday kalitesi daha yüksek; CPU PyTorch p95 102,80 ms; D49 ONNX ölçümü yok | Çevrimdışı referans |
| MiniLM semantik | Güvenli dev cutoff yok; ek encoder ve kavram bakım maliyeti | Otomatik yol kapalı |

M0 sınırlı router ile M2'nin 22 kategori başlığı farklı görev kapsamındadır;
yalnız kategori F1 farkından ürün geçişi kararı çıkarılmaz. Model p95 ile iki
kural geçişi/IPC/policy içeren M3 p95'i ayrı tutulur. Ölçümler yerel CPU'dadır;
staging, yük testi veya telefona genellenmez.

## Lisans ve bakım

Sabit revision'lı yerel model registry'lerinde DistilBERTurk ve BERTurk `mit`,
MiniLM `apache-2.0` olarak kayıtlıdır. Model kaynağı/revision kayıtları
[encoder registry](../../ml/models/registry.json) ve
[semantic registry](../../ml/models/semantic-registry.json) içindedir.
Bu kayıtlar veri kullanım hakkı veya mağaza/yayın kabulü yerine geçmez.
Ağırlık dağıtımı bu adımda yapılmaz; seçilen artifact/tokenizer ve lisans/notice
dosyalarının dağıtım paketinde korunması yayın işinde doğrulanmalıdır.

M0 seçimi, mevcut kuralların test/sözlük bakımını sürdürür. M3'ü etkinleştirmek
artifact dağıtımı ve SHA kontrolü, ORT sürümü/platform uyumu, timeout/fallback,
kalibrasyon ve drift takibi gerektirir. Ölçülmemiş fayda için bu maliyet ürün
yoluna eklenmez. FP32 seçimi, bu W11 çalışmalarını somut tek adaya daraltır.

## Yeniden değerlendirme ve sonuçlar

- D51 artifact/adapter ve hash/fallback doğrulaması, D52 provenance sözleşmesi,
  D53 shadow/120 ms timeout, D54–D55 izleme/rollback kapıları eski plan sırasıyla
  sürer. Bu karar bunların tamamlandığı anlamına gelmez.
- Shadow varsayılan kullanıcı davranışını değiştirmeden ölçüm üretmelidir.
  Etkin model koşulları ancak bağımsız etiketli değerlendirmede yeni yanlışlar,
  NOT/OR/fiyat/unparsed korunumu, alan desteği ve kalibrasyonla birlikte kanıtlı
  fayda gösterirse yeniden değerlendirilebilir; test setine uyarlama yapılmaz.
- Provider yeteneği ve gerçek iOS/Android/STT kabulü ayrı kalır. Kullanıcının
  kararıyla fiziksel testler kodlama sonundadır; `VERIFY_REQUIRED` kaldırılmaz.
- Yeni eğitim veya daha fazla veri çalışması iptal edilmedi; başarısız deneyler
  açıkça kayıtlıdır. W10 kapanışı, modelin üretime alınmasıyla eş anlamlı değildir.

Kanıt: [W10 kapısı](../quality/nlp-w10-gate.md), [W9](../quality/nlp-w9-gate.md),
[D47](../quality/w10-d47-semantic.md), [D48](../quality/w10-d48-calibration.md),
[D49 JSON](../quality/w10-d49-onnx.json). ADR-0015'in semantik güvenlik kuralları korunur.
