<div align="center">

<br />

<img src="assets/readme/hero.tr.svg" alt="HeH — Söyle. Anlamı koru. Aramaya dönüştür." width="100%" />

<br />

### Doğal Türkçe ifadeden, açıklanabilir ürün aramasına.

Sesli veya yazılı ürün tarifini **düzenlenebilir, kaynağı izlenebilir arama kriterlerine** dönüştüren mobil uygulama. Türkçe NLP, çevrimdışı model eğitimi ve güvenli arama bağlantıları tek bir akışta.

<p>
  <a href="#ekranlar">Ekranlar</a> ·
  <a href="#nlp-mimarisi">NLP mimarisi</a> ·
  <a href="#model-eğitimi-ve-deneyler">Model eğitimi</a> ·
  <a href="#kalite-ve-ölçümler">Ölçümler</a> ·
  <a href="#mühendislik-kararları">Tasarım kararları</a> ·
  <a href="#yerel-kurulum">Kurulum</a> ·
  <a href="#geliştirme-durumu">Durum</a> ·
  <a href="README.md">English</a>
</p>

[![CI](https://github.com/DuranGZR/HeH/actions/workflows/ci.yml/badge.svg)](https://github.com/DuranGZR/HeH/actions/workflows/ci.yml)
[![Security](https://github.com/DuranGZR/HeH/actions/workflows/security.yml/badge.svg)](https://github.com/DuranGZR/HeH/actions/workflows/security.yml)

<sub>Turkish NLP · DistilBERTurk / BERTurk · ONNX Runtime · FastAPI · React Native / Expo</sub>

</div>

---

## Neden HeH?

“3000 TL altında siyah mont, deri olmasın” basit bir anahtar kelime listesi değildir. Bir ürün tipi, renk, **hariç tutulan fiyat sınırı** ve **negatif koşul** içerir. HeH bu ayrımı API sözleşmesinde korur; sade sonuç ekranında seçili kriterler gösterilir.

Projenin odağı yalnızca varlık tanımak değil; **dilsel niyeti, kullanıcı kontrolünü ve sağlayıcının gerçekten desteklediği filtreleri birbirinden ayırmak**. Model tahmini veya tanınan bir kelime, tek başına uygulanmış filtre sayılmaz.

1. Ürünü Türkçe yaz veya cihazın konuşma tanıma özelliğiyle söyle.
2. Çıkarılan kriterleri, alternatifleri ve hariç tutulan koşulları incele.
3. Gerekirse kriterleri düzenle veya kaldır.
4. Oluşturulan Trendyol bağlantısını kendin aç.

HeH bağımsız bir projedir; Trendyol'un resmi uygulaması değildir. Ürün kataloğu sunmaz veya ürün sonuçlarını scrape etmez; arama bağlantısı oluşturur.

### Temel yetenekler

- **Türkçe sorgu anlama:** Yerel karakter normalizasyonu, fiyat ifadeleri, varlık çıkarımı, olumsuzlama ve AND/OR grupları.
- **Açıklanabilir, düzenlenebilir çıktı:** Kaynak bilgisi, mevcut karakter aralıkları ve açık inceleme durumlarıyla tipli kriterler.
- **Gerçek ML deneyleri:** Lineer baseline, DistilBERTurk/BERTurk eğitimi, BIO hizalama, değerlendirme, kalibrasyon deneyleri ve ONNX export.
- **Kontrollü model serving:** Hash kontrollü artifact'lar, süre sınırı ve deterministik fallback ile isteğe bağlı shadow inference.
- **Mobil arama akışı:** Yazı veya cihaz konuşma tanıması, açık/koyu tema, yerel geçmiş ve native widget entegrasyon kodu.

**Aktif varsayılan: ürün kriterlerini M0 kuralları üretir.** Eğitilmiş transformer modelleri aktif filtre üretimine terfi ettirilmemiştir.

## Marka kimliği

HeH, referanstaki **siyah (`#000000`), beyaz (`#FFFFFF`) ve açık gri (`#F2F2F2`)** renklerini kullanır. İkonda küçük harfli **heh.** kelime logosu yer alır; ürün adı **HeH** olarak yazılır.

<table>
  <tr>
    <td align="center"><img src="frontend/assets/brand/HeH-app-icon-mono-v2.png" alt="HeH açık tema ikonu: siyah üzerinde beyaz" width="150" /><br /><strong>Açık</strong> · Siyah / Beyaz</td>
    <td align="center"><img src="frontend/assets/brand/HeH-app-icon-inverse-v2.png" alt="HeH koyu tema ikonu: beyaz üzerinde siyah" width="150" /><br /><strong>Koyu</strong> · Beyaz / Siyah</td>
  </tr>
</table>

Onaylanan tasarımlar uygulama ikonu olarak, iOS için açık/koyu varyantlarıyla yapılandırıldı. Gerçek ana ekran görünümü cihazda doğrulanmalıdır.

## Ekranlar

<table>
  <tr>
    <td align="center"><strong>Ses veya yazı</strong></td>
    <td align="center"><strong>Doğal Türkçe sorgu</strong></td>
    <td align="center"><strong>Açıklanabilir kriterler</strong></td>
  </tr>
  <tr>
    <td><img src="assets/readme/home-light.png" alt="HeH sade sesli arama ana ekranı" width="260" /></td>
    <td><img src="assets/readme/query-light.png" alt="En fazla 3000 TL siyah M beden erkek mont sorgusunun yazıldığı ekran" width="260" /></td>
    <td><img src="assets/readme/results-light.png" alt="Gerçek M0 yanıtındaki seçili ürün, fiyat, renk ve beden kriterleri" width="260" /></td>
  </tr>
</table>

<details>
<summary><strong>Koyu tema</strong></summary>
<br />

<p align="center">
  <img src="assets/readme/home-dark.png" alt="HeH koyu tema ana ekranı" width="260" />
  &nbsp;&nbsp;
  <img src="assets/readme/results-dark.png" alt="HeH koyu temada kriter ve kısmi arama ekranı" width="260" />
</p>

</details>

_Gerçek uygulamanın 390 piksel genişliğinde mobil boyutlu development web önizlemesinden, 3 Aralık 2026'da alındı. Ana ekran çekimleri mikrofonun bekleme durumunu gösterir; bu web önizlemesinde native ses servisi yoktur. Sonuç ekranı yerel FastAPI'nin gerçek M0 yanıtını kullanır; native mikrofon veya fiziksel cihaz kabulü göstermez. Yerel API yanıtları değiştirilmeden kullanıldı. Ekran görüntüleri mevcut arayüzü olduğu gibi gösterir._

## NLP mimarisi

HeH'nin merkezinde **tipli bir arama niyeti sözleşmesi** bulunur. Kullanıcı cümlesi doğrudan sağlayıcı URL'sine çevrilmez. Önce anlam çıkarılır; ardından bu anlamın hangi parçalarının güvenle uygulanabildiği çözülür.

```mermaid
flowchart TD
    A["Türkçe metin / cihaz STT çıktısı"] --> B["Normalizasyon ve ASR alias kuralları"]
    B --> C["M0: fiyat, varlık, NOT / OR çözümleme"]
    C --> D["SearchIntentV2 · tipli AST"]
    D --> E["Sağlayıcı yetenekleri ve kanıt denetimi"]
    E --> F["Uygulanan / metinle taşınan / uygulanamayan"]
    F --> G["Düzenlenebilir kriterler + kullanıcı onayı"]
    G --> H["Doğrulanmış HTTPS arama bağlantısı"]
    B -. "isteğe bağlı shadow" .-> I["DistilBERTurk · ONNX FP32 · ayrı worker"]
    I -. "karşılaştırma ve inceleme adayları" .-> J["Aktif filtreleri değiştirmez"]
```

**Varsayılan ürün yolu M0 kurallarıdır.** Transformer modelleri gerçekten eğitilmiş ve ONNX serving altyapısı uygulanmıştır; modelin aktif filtre üretimine geçişi onaylanmamıştır. Shadow modu bu sınırı korur.

### Türkçe anlamı koruyan çözümleme

| Dil özelliği       | HeH'nin yaklaşımı                                                                                                    |
| ------------------ | -------------------------------------------------------------------------------------------------------------------- |
| Türkçe karakterler | Unicode normalizasyonu ve Türkçe `İ → i`, `I → ı` dönüşümü.                                                          |
| Fiyat ve sayılar   | Sayısal ifadeler, aralıklar, para birimi ve dahil/hariç sınırlar tipli değerlerle temsil edilir.                     |
| Olumsuzlama        | “Deri olmasın” gibi ifadeler `must_not` / `not_in` olarak korunur; pozitif filtreye çevrilmez.                       |
| Alternatifler      | OR koşulları `any_of`, birlikte istenenler `all_of`, dışlamalar `not` gruplarında tutulur.                           |
| Varlıklar          | Kategori, marka, renk, beden, cinsiyet, materyal, özellik ve model alanları ontology/alias kaynaklarıyla çözümlenir. |
| Belirsizlik        | Çözülemeyen koşullar görünür kalır; `review_required` ve `abstain` durumları sessiz tahminin önüne geçer.            |

**“3000 TL altında” ile “en fazla 3000 TL” aynı şey değildir.** İlkinde üst sınır hariçtir. Sağlayıcı bu sınırı aynen uygulayamıyorsa HeH bunu sessizce dahil sınıra yuvarlamaz.

### Kelime listesinden daha fazlası: SearchIntentV2

Sözleşme; kriterin alanını, operatörünü, değerini, olumluluk/olumsuzluğunu, zorunluluğunu ve kaynağını taşır. Kaynak `rule`, `ml_candidate` veya `user_edit` olabilir. Mevcut karakter aralıkları, `normalized_query` üzerinde Unicode codepoint koordinatlarıyla tanımlıdır; her kriterin konum bilgisi olmak zorunda değildir.

Aşağıdaki bölüm bir **sözleşme özeti**; tam HTTP yanıtı değildir:

```json
{
  "field": "price",
  "operator": "lte",
  "value": {
    "min_amount": "0",
    "max_amount": "3000",
    "min_inclusive": true,
    "max_inclusive": false,
    "currency": "TRY"
  },
  "polarity": "positive",
  "modality": "must",
  "provenance": "rule"
}
```

`lte` operatör adı tek başına fiyat sınırının anlamını vermez; `max_inclusive: false` da sözleşmenin parçasıdır. Para değerleri ondalık hassasiyeti korumak için string olarak taşınır. Confidence değerleri kalibre edilmiş doğruluk olasılığı olarak sunulmaz.

Kaynak: [domain sözleşmesi](backend/src/heh_api/domain/search_intent.py) · [Türkçe kurallar](backend/src/heh_api/infrastructure/nlp/rules) · [ontology](backend/src/heh_api/data/ontology).

### Anlamak ile uygulamak ayrı işlemlerdir

| Çözümleme sonucu  | Kullanıcıya ne ifade eder?                                            |
| ----------------- | --------------------------------------------------------------------- |
| `applied_filters` | Mevcut kanıt ve eşleme kurallarıyla URL'ye eklenen filtreler.         |
| `query_only`      | Filtre olarak doğrulanmamış, yalnız arama metniyle taşınan kriterler. |
| `unsupported`     | Anlamı korunmasına rağmen sağlayıcıya güvenle uygulanamayan koşullar. |

Güncel ekran görüntüsü **en fazla 3000 TL, siyah erkek mont ve M beden** isteğini gösterir. Sonuç ekranı seçili kriterlerle sınırlıdır. Uygulanan, metinle taşınan ve uygulanamayan koşullar API sözleşmesinde ayrı tutulur; negatif koşul pozitif filtreye çevrilmez.

Provider eşlemeleri sürümlü ve hash kontrollüdür. Web kanıtlarının geçerliliği süreyle sınırlıdır; **web doğrulaması mobil uygulama filtre kabulü sayılmaz**. İstemciden gelen ham filtre kimlikleri güvenilir kabul edilmez.

Kaynak: [arama servisi](backend/src/heh_api/application/search_service.py) · [URL oluşturucu](backend/src/heh_api/infrastructure/trendyol/url_builder.py) · [kanıt denetimi](backend/src/heh_api/infrastructure/trendyol/evidence.py).

### Bağlantıdan önce anlamı netleştirme

`SearchGuidance`, parse ve düzenleme/resolve yanıtlarında **ready**, **partial** ve **clarify** durumlarını ayırır. Anlam açıkken yalnız sağlayıcı desteğinin eksik olması gereksiz bir soru üretmez. Anlam belirsizse soru gösterilir; sorgu netleşene kadar dış bağlantı açılmaz.

| İfade veya işlem | Sonuç |
| :--- | :--- |
| `mont veya laptop` | İki kategori görünür kalır; hangi ürün türünün arandığı sorulur. |
| `en fazla üç bin lira civarı mont` | Yaklaşık tercih görünürdür; kesin `prc=0-3000` filtresine dönüşmez. |
| `Nike olmasın demiyorum` | Geri alınan dışlama çözümsüz korunur; marka koşulu uydurmak yerine soru sorulur. |
| iPhone 15 Pro sorgusunda rengi kaldırma | Açık model kriteri resolve sırasında korunur; silinen renk geri gelmez. |

Teknik karşılaştırmalar tipli `QuantityValue` ile taşınır: ondalık miktar, birim, özellik kimliği, karşılaştırma ve dahil/hariç sınır. RAM, depolama ve ağırlık ayrıdır; çelişen sınırlar netleştirilir. Sayıyla/yazıyla birimler aynı tanıma ve model koruma kurallarını kullanır; `120 hertz` TL fiyatına karışmaz.

Monitör profili artık canlı web'de doğrulanan **Samsung VEYA Dell + 5.000–10.000 TL** birleşimini uygular. **En az 120 Hz ve beyaz NOT API sözleşmesinde desteklenmeyen koşullardır**; minimum yerine tek bir 120 Hz seçeneği, dışlama yerine pozitif renk uydurulmaz.

Tanınan fiyat koşulları ürün anahtar kelimelerini kirletmeden yapısal niyette tutulur. Tanınan model kimlikleri ortak OR, NOT ve çelişki çözümlemesine katılır. Model kapsamı sınırlıdır; bu, genel bir sohbet modeli yerine deterministik netleştirme akışıdır.

Kaynak: [rehber politikası](backend/src/heh_api/domain/search_guidance.py) · [arayüz bağlantısı](frontend/src/features/search/components/CriteriaReview.tsx) · [anlam regresyonları](backend/tests/unit/test_nlp_composition_upgrade.py).

### Filtrelerle birlikte görünür arama metni

İlk parse ve sonraki düzenlemelerde aynı derleyici çalışır. Doğrulanan ölçütler URL filtrelerinde kalır; **IPS ve USB-C** gibi pozitif özellikler temiz kelimelere dönüşür. `LinkResolution.search_text`, gerçek q metnini gösterir ve URL ile eşitliği doğrulanır. API metinle aramayı doğrulanmış filtreden ayırır. Doğrulanmayan OR grupları AND kelimelerine sıkıştırılmaz; uygulanamayan sayısal sınırlar ve dışlamalar sözleşmede korunur.

<p align="center"><img src="assets/readme/hybrid-keywords.png" alt="HeH gerçek arayüzünde ips usb-c arama metni, doğrulanmış filtreler ve uygulanamayan koşullar" width="300" /></p>

_3 Aralık 2026, yerel API'li gerçek geliştirme web arayüzü. Seçili pozitif anahtar kelimeler mağaza arama metnine taşınır. Telefon kabulü ve mağaza sonuç ilgililiği henüz doğrulanmadı._

Kaynak: [arama derleyicisi](backend/src/heh_api/infrastructure/trendyol/url_builder.py) · [hibrit regresyonlar](backend/tests/unit/test_search_text_compiler.py).

## Model eğitimi ve deneyler

ML çalışması API ortamından ayrılmıştır. `ml/` kendi bağımlılık kilidi, eğitim araçları, model kayıtları, token hizalama ve değerlendirme testleriyle çalışır. Runtime imajı eğitim yapmak için PyTorch veya Transformers yüklemez.

| Katman                   | Uygulanan çalışma                                                                       | Bugünkü rolü                                              |
| ------------------------ | --------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| **M0 · kurallar**        | Türkçe normalizasyon, varlık/fiyat çıkarımı, mantık grupları ve güvenli çözümleme.      | Aktif ürün kriterlerinin kaynağı.                         |
| **M1 · lineer baseline** | Karakter TF-IDF ve lojistik regresyon; üç başlıkla çevrimdışı karşılaştırma.            | Referans deney; aktif arama yolunda değil.                |
| **DistilBERTurk**        | `dbmdz/distilbert-base-turkish-cased` fine-tuning; slot, kategori ve OOD başlıkları.    | Seçilen ONNX FP32 shadow adayı.                           |
| **BERTurk**              | `dbmdz/bert-base-turkish-cased` ile gerçek eğitim ve aynı split üzerinde karşılaştırma. | Daha büyük referans model.                                |
| **Semantik eşleme**      | Çok dilli MiniLM ile aday tamamlama deneyi.                                             | Güvenli eşik bulunamadığı için otomatik tamamlama kapalı. |

### Eğitim disiplini

- **625 geliştirme sorgusu**, grup bazlı **437 / 94 / 94** train/dev/test ayrımı; sabit seed ve kayıtlı split kimlikleri.
- Türkçe karakter aralıklarından subword token'lara hizalama ve **17 BIO slot etiketi**; özel/devam/padding token'larında loss maskesi.
- **22 kategori** ve iki sınıflı OOD başlığı; slot, kategori ve OOD görevleri birlikte eğitilir.
- İki transformer için **10 epoch**, batch **8**, gradient accumulation **2**, learning rate **5e-5**.
- Checkpoint seçimi yalnız dev ölçümlerinden yapılır. Tam DistilBERTurk tekrarında checkpoint, eğri ve tahmin hash'leri eşleşmiştir.

**Bu 625 sorgunun tamamı geliştirme sürecinde görülmüştür.** Grup ayrımı veri sızıntısını azaltır; sonuçları bağımsız, hiç görülmemiş nihai ürün kabulüne dönüştürmez. Ham korpus ve model ağırlıkları bu depoda yayımlanmaz; public checkout eğitim verisini içermez.

### ONNX ve kontrollü serving

FP32 export, 625 ham ve 625 normalize girdide PyTorch span/kategori/OOD kararlarıyla eşleşti. **INT8 eşdeğerlik kontrolünü geçmedi**; FP16 ise ölçülen CPU RAM maliyeti nedeniyle seçilmedi. Daha küçük dosya, tek başına daha iyi serving kararı sayılmadı.

İsteğe bağlı shadow yolu şu sınırlarla çalışır:

- Model, tokenizer ve manifest için **SHA-256 doğrulaması**; ayrı ve önceden ısıtılmış worker.
- **120 ms worker deadline**; meşgul worker için kuyruk biriktirmeden M0'a dönüş.
- Timeout/hata durumunda worker kapatılır; M0 kriterleri korunur. Deadline uçtan uca HTTP gecikme garantisi değildir.
- Model mention'ları fiyat sınırı, NOT/OR anlamı veya provider filtre kimliği belirlemez.
- Kalibrasyon kabulü geçmediği için güven eşikleri onaylanmış değildir; ham skor “doğruluk olasılığı” olarak kullanılmaz.

Kaynak: [ML araçları ve kurulum](ml/README.md) · [eğitim](ml/heh_nlp/train.py) · [token hizalama](ml/heh_nlp/prepare_tokens.py) · [ONNX export](ml/heh_nlp/export_onnx.py) · [shadow süreç yönetimi](backend/src/heh_api/services/shadow_process.py) · [model kayıtları](ml/models/registry.json).

## Mühendislik kararları

| Sorun                                                                      | Karar                                                                                        | Pratik sonuç                                                                             |
| :------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------- |
| Tanınan bir koşulun uygulanabilir marketplace filtresi olmayabilir.        | `SearchIntentV2` ile `LinkResolution` ayrıldı.                                               | Sağlayıcı desteği uydurulmadan anlaşılan niyet görünür kalır.                            |
| URL üretirken fiyat sınırı veya olumsuzlama anlam değiştirebilir.          | Dahil/hariç sınırları ve mantık grupları korunur; desteklenmeyen koşullar açıkça bildirilir. | Fiyat aralığının sessizce genişlemesi ve NOT koşulunun pozitif filtreye sızması önlenir. |
| Transformer kaçırılan varlıkları bulurken yeni yanlış adaylar ekleyebilir. | M0 yetkili tutuldu; model opt-in shadow modunda karşılaştırılır.                             | Ürün yetkisi verilmeden model davranışı incelenir.                                       |
| İstek zaman aşımından sonra model işi devam edebilir.                      | Ayrı worker, süre sınırı ve hata halinde süreç kapatma.                                      | Fallback korunur; iptal edilemeyen model işleri birikmez.                                |
| Bir kriteri düzenlemek orijinal cümleyi yeniden yorumlamamalıdır.          | Parse ve resolve endpoint'leri ayrıldı.                                                      | Düzenleme sonrası bağlantı deterministik biçimde yeniden çözülür.                        |
| Misafir araması hesap veya DB gerektirmemelidir.                           | Temel parse/resolve akışı DB'den bağımsız tutuldu.                                           | Hesap sağlayıcısı işi ertelenirken misafir araması çalışır.                              |

## Kalite ve ölçümler

Aşağıdaki değerler **1 Aralık 2026'ya kadar kaydedilmiş yerel geliştirme koşumlarına** aittir. README hazırlanırken modeller yeniden eğitilmedi; bunlar canlı servis veya gerçek telefon performansı iddiası değildir.

| Değerlendirme                   | Sonuç                                                                              | Yorumlama sınırı                                                                           |
| ------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| M0 golden regresyon             | 227 sorgu; fiyat F1 **0,9847**, NOT exact **1,0**, negatif filtre sızıntısı **0**. | Geliştirme regresyonu; genel dil doğruluğu veya %100 satır eşliği değil.                   |
| DistilBERTurk strict slot F1    | **0,9472**                                                                         | 94 sorguluk geliştirme test split'i.                                                       |
| DistilBERTurk kategori macro F1 | **0,9762**                                                                         | Aynı split; bağımsız ürün kabulü değil.                                                    |
| DistilBERTurk OOD macro F1      | **1,0**                                                                            | Yalnız **5 OOD örneği**; genelleme kanıtı için yetersiz.                                   |
| M0 parse p95 / resolve p95      | **33,66 / 14,61 ms**                                                               | Yerel Windows loopback; 8 eşzamanlı istemci, işlem başına 64 istek.                        |
| Shadow parse p95 / resolve p95  | **54,69 / 21,32 ms**                                                               | Aynı yük; meşgul worker nedeniyle 64 parse isteğinin yalnız 10'unda model karşılaştırması. |

**Modelin zayıf alanları da izlenir:** aynı test split'inde model-adı slot F1'i **0,625** seviyesindedir. Transformer'ın bazı kaçırılmış alanları bulması, eklediği yanlış adayları veya küçük veri desteğini ortadan kaldırmaz. Bu nedenle aktif filtre yetkisi M0'da kalır.

Son kayıtlı yazılım doğrulaması: backend **636 public + 14 özel veri testi**, frontend **38 suite / 253 test**; ML **51 public + 3 özel veri testi**. Önceki DB kabulünde 8 ayrılmış PostgreSQL entegrasyon testi geçti; DB kodunu değiştirmeyen W17 kapsamında yeniden çalıştırılmadı. Public CI yalnız public kaynakla çalışır; özel korpus kontrollerinin geçtiğini iddia etmez. Ham deney raporları yereldir ve bu public depoya dahil değildir.

Ayrı, geliştirici tarafından yazılmış 22 sorguluk stress seti karma NOT/OR, ondalık/sözlü fiyat, çelişkili sınırlar ve desteklenmeyen koşulları denedi. Olumsuz fiyat aralığı hatası yakalanıp ilk olarak parser **1.1.2** ve yedi regresyon testiyle düzeltildi (güncel parser: **1.5.0**). Gerekçeli beklenti düzeltmelerinden sonra 22 kontrol geçti; bu küçük sentetik set genel NLP doğruluğu değildir. İlk beklentiler ve düzeltme gerekçeleri yerelde korunur.

NLP iyileştirmesinde eşdeğer Türkçe büyük harf, Unicode, boşluk, fiyat yazımı ve koşul sırası için **20 metamorfik kontrol** eklendi. Semantik golden sürümü eski dosyayı korur; yalnız bir gerekçeli beklenti değişir: Galaxy S24 dışlaması tüm Samsung ürünlerini dışlamaz.

Değişmeyen **188 sorguluk geliştirme dev+test** split'inde güncel kuralların core alan F1'i **0,9749**, tüm ölçülen alanlarla F1'i **0,9667**, NOT exact doğruluğu **0,9468**. Model kimliği precision / recall / F1'i **0,5000 / 0,3571 / 0,4167**; sınırlı kapsam ve etiket sınırı tutarsızlıkları skordan saklanmaz. Bunlar bütün niyetin veya bağımsız ürün kabulünün doğruluğu değildir. Evaluator artık gerçek model tahminlerini ölçer; önceki sabit boş tahmin mantığının tarihsel raporu ayrıca korunur.

Ayrı **72 sorguluk karmaşık koşul seti**, **24 senaryo ailesi /19 kategoriyi**, konuşma dolgusu ve Unicode/büyük harf varyantlarıyla kapsar. Anlam kontrolleri geçti; eşdeğer varyantlar bağımsız örnek değildir. Her senaryo bilerek desteklenmeyen koşul veya belirsizlik içerir: bağlantı kapsamı **60 kısmi /12 netleştirme /0 tam filtrelenmiş link**. Bu ayrım parser doğruluğunu, canlı ürün verisinde bütün koşulları uygulayabilmekten ayrı tutar. HeH'in şu an canlı ürün kataloğu yoktur.

## Sistem yapısı

| Katman                 | Teknoloji                                                     | Sorumluluk                                                         |
| :--------------------- | :------------------------------------------------------------ | :----------------------------------------------------------------- |
| Mobil / web            | Expo SDK 58, React Native 0.88, TypeScript                    | Arama ekranları, kriter düzenleme, temalar, native entegrasyonlar. |
| API ve sözleşme        | FastAPI, Pydantic                                             | Doğrulanan parse/resolve istekleri ve tipli yanıtlar.              |
| Ürün NLP               | Deterministik Python kuralları, sürümlü ontology ve alias'lar | Türkçe anlam ve aktif kriter üretimi.                              |
| Çevrimdışı ML          | TF-IDF / lojistik regresyon, Türkçe transformer encoder'ları  | Eğitim, hizalama, karşılaştırma, kalibrasyon ve export.            |
| İsteğe bağlı inference | ONNX Runtime, tokenizers, NumPy                               | Eğitim stack'i olmadan ayrı süreçte CPU shadow çalışması.          |
| Yerel geçmiş           | Native SQLite; web localStorage                               | Saklama süresi, opt-out, temizleme ve replay.                      |
| Altyapı                | Docker Compose, TLS proxy, GitHub Actions                     | Yerel/staging yapılandırma, kalite ve güvenlik kontrolleri.        |

```text
frontend/          React Native / Expo, TypeScript, ekranlar, STT, yerel geçmiş, widget'lar
backend/           FastAPI, NLP kuralları, SearchIntentV2, provider çözümleme, shadow serving
ml/                İzole eğitim, BIO hizalama, değerlendirme, kalibrasyon, ONNX export
infrastructure/    Compose, staging ve TLS proxy yapılandırması
tests/fixtures/    İstemci/sunucu ortak sentetik URL güvenlik örnekleri
assets/brand/      HeH logo konsepti
assets/readme/     README kapağı ve gerçek arayüz görüntüleri
.github/           Kalite ve güvenlik workflow'ları
```

Mobil uygulama cihazın native konuşma tanımasını kullanır; backend'e transkript gönderir. Kesinleşen sonuç otomatik ilerler; kesilen konuşmanın ara metni NLP'ye gönderilmeden önce kullanıcı tarafından kontrol edilir. Uzun istekler için oturum en fazla 45 saniyedir; native servis daha erken sonlandırabilir. `ayfon on beş` gibi model sayıları bağlamda `iPhone 15` olur; yanındaki fiyat ve ölçüler bu dönüşümden korunur. Misafir parse/resolve akışı **veritabanı ve hesaptan bağımsızdır**. Yerel geçmiş native tarafta SQLite, web'de localStorage ile tutulur; saklama süresi ve temizleme/opt-out kontrolleri vardır. iOS/Android widget entegrasyonları kaynakta mevcuttur; fiziksel cihaz kabulü bekler.

### API yüzeyi

| Endpoint                          | Görev                                                                 |
| --------------------------------- | --------------------------------------------------------------------- |
| `POST /api/v1/search/parse`       | Metin → `SearchIntentV2` + ilk `LinkResolution`; tek round trip.      |
| `POST /api/v1/search/resolve`     | Kullanıcının düzenlediği niyeti NLP'yi yeniden çalıştırmadan çözümle. |
| `GET /api/v1/search/capabilities` | Mevcut sürümlü sağlayıcı yeteneklerini öğren.                         |

Örnek parse isteği:

```json
{
  "text": "3000 TL altında siyah mont, deri olmasın",
  "locale": "tr-TR",
  "input_source": "text"
}
```

Yanıtta `intent`, `resolution`, `warnings`, `confidence_state`, `parser_version`, `nlp_mode` ve `onnx_model_version` bulunur. `onnx_model_version` dolu olması modelin aktif filtre yetkisi aldığı anlamına gelmez. Yerel geliştirmede interaktif sözleşme: `http://127.0.0.1:8000/docs`.

## Yerel kurulum

Python **3.12+**, **uv** ve [frontend/.node-version](frontend/.node-version) ile uyumlu Node gerekir. pnpm sürümü [frontend/package.json](frontend/package.json) içinde **12.10.1** olarak sabitlenmiştir.

**1. Ortam dosyaları**

| Örnek                                                                      | Yerel hedef                                                 |
| -------------------------------------------------------------------------- | ----------------------------------------------------------- |
| [backend/.env.example](backend/.env.example)                               | `backend/.env`                                              |
| [frontend/.env.example](frontend/.env.example)                             | `frontend/.env`                                             |
| [infrastructure/.env.staging.example](infrastructure/.env.staging.example) | `infrastructure/.env.staging` — yalnız staging kurulumunda. |

İlk iki örneği aynı klasörde `.env` olarak kopyala. Varsayılan rules/misafir yolu için hesap sağlayıcısı veya model bundle'ı gerekmez. Gerçek `.env` dosyalarını Git'e ekleme.

**2. Backend — ilk terminal**

```sh
cd backend
uv sync --frozen --dev --extra inference
uv run python -m heh_api
```

**3. Uygulama — ikinci terminal**

```sh
cd frontend
pnpm install --frozen-lockfile
pnpm start
```

Web için Expo terminalinde `w` kullan. Native STT ve widget'lar uygun native development build gerektirir; web önizlemesi bunların yerine geçmez. `EXPO_PUBLIC_HEH_API_URL` çalıştırdığın ortamdan erişilebilir olmalıdır: aynı bilgisayarda web için `http://127.0.0.1:8000`, Android emülatöründe `http://10.0.2.2:8000`. Yerel ağ cihazı için erişilebilir host ve geliştirme CORS ayarlarını birlikte düzenle. Internal/release profilleri gerçek HTTPS API ve kapalı mock bayrakları ister.

### Doğrulama komutları

Backend klasöründe:

```sh
uv run --extra inference ruff format --check .
uv run --extra inference ruff check .
uv run --extra inference mypy --platform linux src tests scripts
uv run --extra inference mypy --platform win32 src tests scripts
uv run --extra inference pytest -q
uv run python scripts/generate_contracts.py --check
uv run python -m scripts.check_repository
```

Frontend klasöründe `pnpm check`; ML klasöründe:

```sh
uv sync --frozen --extra training --extra export --dev
uv run --extra training --extra export pytest -q
```

Varsayılan testler özel araştırma verisini gerektirmez. `private_data` testleri yalnız yerel korpus mevcutsa ayrıca `pytest -m private_data` ile çalıştırılır. PostgreSQL integration testleri yalnız açıkça ayrılmış, silinebilir **`heh_test_*`** veritabanı ve `HEH_TEST_DATABASE_URL` ile çalıştırılmalıdır.

## Güvenlik ve gizlilik

- Sağlayıcı URL'leri HTTPS/host/yol/parametre kontrollerinden geçer; istemci ve backend ortak sentetik URL regresyonları kullanır.
- API istek boyutu ve hız sınırları uygular; ham kullanıcı metni, ses, token ve tam sorgu URL'leri uygulama loglarına yazılmaz.
- Backend Sentry entegrasyonu varsayılan kapalıdır; yalnız DSN verildiğinde izin verilen alanlarla temizlenmiş hata olayları gönderir. NLP gözlemi sorgu içeriği yerine toplu sayaçlar kullanır.
- Model dosyaları hash kontrollüdür; ağırlıklar runtime imajına veya Git'e gömülmez. Serving sırasında online eğitim yapılmaz.
- Planlar, `AGENTS.md`, kök `docs/`, `data/` ve `evidence/` yereldir. Gerçek `.env`, ham kullanıcı/ses verisi, dump ve signing dosyaları Git/build dışında tutulur. Çalışan uygulamanın ontology ve mapping kaynakları backend paketinde sürümlenir.

## Geliştirme durumu

**Aktif geliştirme / yayın öncesi.** Metin araması, kriter düzenleme, güvenli provider çözümleme, çevrimdışı ML deneyleri ve kontrollü shadow altyapısı mevcuttur. Açık/koyu HeH ikonları native uygulama yapılandırmasına bağlandı; gerçek cihaz kabulü bekliyor.

| Alan                                    | Durum                                                                            |
| --------------------------------------- | -------------------------------------------------------------------------------- |
| M0 ürün NLP yolu                        | Aktif varsayılan; kurallar ve regresyon kontrolleri mevcut.                      |
| Transformer modelleri                   | Eğitildi; DistilBERTurk ONNX FP32 yalnız opt-in shadow adayı.                    |
| Hesap ve cloud senkron                  | Kapalı; yeni kimlik sağlayıcısının seçimi ve adaptör değişimi ertelendi.         |
| Native ses / widget / cihaz performansı | Kod ve yazılım kontrolleri mevcut; gerçek iOS/Android kabulü bekliyor.           |
| Bağımsız NLP kabulü                     | Geliştirme verisinden ayrı nihai değerlendirme bekliyor.                         |
| İç dağıtım                              | Manuel EAS `rc` hazırlığı mevcut; imzalı APK/IPA ve kurulum kabulü tamamlanmadı. |

Yazılım testleri; gerçek cihaz, canlı sağlayıcı, canlı alarm teslimi veya yayın onayı yerine geçmez. Modelin aktif filtrelere terfisi ve ürün yayını, açık kabul koşulları tamamlanmadan yapılmaz.
