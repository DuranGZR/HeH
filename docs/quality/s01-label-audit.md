# S01 — Etiket Doğruluğu, İnceleme Kaydı, Tutarsızlık Listesi ve Kritik Kural Denetimi

29.11.2026 sonraki inceleme: aşağıdaki hash'ler ve sonuçlar bu belgenin ilk S01
çalışmasına aittir. Güncel 50 niteleyici düzeltmesi ve manifestler için
`nlp-quality-iteration.md` ve `nlp-attribute-label-review.json` kullanılır.
72 sorguluk dilimde hata görülüp kural geliştirildiğinden bu dilim artık
regresyon setidir; nihai bağımsız kabul kanıtı değildir.

- **Tarih (UTC):** `2026-11-29`
- **Kapsam:** `HEH_MASTER_PLAN_V2_NLP.txt` — **S01 (Etiket doğruluğu ve kritik kurallar)**
- **Durum:** `SOFTWARE_PASS` *(yazılım kuralları + etiket bütünlüğü + bağımsız 72 sorguluk kritik kabul dilimi PASS; fiziksel iOS/Android ses ve canlı Trendyol provider kapıları S02/S03 altında `VERIFY_REQUIRED` kalır)*

> [!NOTE]
> Bu belgedeki bütün düzeltmeler el ile Türkçe semantik kurallara ve [handbook.md](file:///c:/Users/duran/Desktop/HEH/data/annotations/handbook.md) sözleşmesine göre yapılmıştır; parser (`M0`) çıktısı hiçbir zaman altın etikete kopyalanmamıştır. Önceki `v1.0` anotasyon ve manifest sürümleri değiştirilmeden arşivlenmiştir.

---

## 1. Korunan Arşiv Sürümleri (`v1.0`)

Etiket değişikliklerinden önceki ham geliştirme korpusu, W7/W8 manifestleri ve önceki split kilidi aşağıdaki arşiv yollarında korunmaktadır:

- `data/annotations/archive/v1.0/seed-v1.jsonl` (`250` kayıt)
- `data/annotations/archive/v1.0/natural-v2.jsonl` (`165` kayıt)
- `data/annotations/archive/v1.0/round2.jsonl` (`120` kayıt)
- `data/annotations/archive/v1.0/asr.jsonl` (`90` kayıt)
- `data/manifests/archive/w7-seed-manifest-v1.0.json`
- `data/manifests/archive/w8-corpus-manifest-v1.0.json`
- `data/manifests/archive/splits-v1.1-pre-s01.json`

Güncel manifest SHA-256 değerleri (`625` kayıtlık geliştirme korpusu):
- [w7-seed-manifest.json](file:///c:/Users/duran/Desktop/HEH/data/manifests/w7-seed-manifest.json): `f86dcec54263bc44442434427542360bafdf175aab8d0c800c190f3d75c7083d` (`250` kayıt)
- [w8-corpus-manifest.json](file:///c:/Users/duran/Desktop/HEH/data/manifests/w8-corpus-manifest.json): `7045ffbcf47d7c2dd424ca41dd1390af0ac081f022e8c24f4e2d6a3817f77745` (`625` kayıt)
- [splits-v1.json](file:///c:/Users/duran/Desktop/HEH/data/manifests/splits-v1.json) kilitli `test` SHA-256: `c42cc742a62c1a7749530fd66f08f34099f3411aecf79f1bb484e3122bfad13d` (`437 / 94 / 94`, sıfır sızıntı)

---

## 2. Fiyat Dahil/Hariç (`min_inclusive` / `max_inclusive`) ve Zorunluluk (`must` / `should`) İncelemesi (`476` Span)

625 geliştirme korpusundaki tüm `476` `price` span'i tek tek sınıflandırılarak boş bırakılmamış (`missing_inclusiveness_count = 0`) ve zorunluluk (`must` vs `should`) alanları doğrulanmıştır:

| `(min_inclusive, max_inclusive, modality)` | Span Sayısı | Yüzey Kuralı / Türkçe Semantiği |
| :--- | ---: | :--- |
| `(True, False, "must")` | `291` | Açık alt sınır olmadan kesin üst sınır hariç (`... altı`, `... altına`, `... altında`, `... den ucuz`) |
| `(True, True, "must")` | `120` | Dahil aralık veya kesin dahil üst sınır (`X-Y TL`, `X ile Y arası`, `... geçmesin`, `... geçmeyen`, `... aşmasın`, `... üstüne çıkmasın`, `... en fazla`, `... en çok`, `... e kadar`) |
| `(False, True, "must")` | `28` | Açık alt sınır hariç (`... üstü`, `... üzeri`, `... den pahalı`, `... den yukarı`, `... den fazla`) |
| `(True, True, "should")` | `35` | Yaklaşık/bütçe/yumuşak ifadeler (`... civarı`, `... gibi`, `... dolayları`, `bütçe(m) ...`, bağlaçsız çıplak `TL` bütçeleri) |
| `(False, False, "must")` | `2` | Çift taraflı hariç (`w8_d37_080`: `20 binden yukarı 35 bin TL altında`; `w8_d37_090`: `12 bin üstü 20 bin altı`) |

### Yakalanan Türkçe Homograf Etiket Hatası (`"altı"` = 6 vs `"altı"` = <)

İlk otomatik taslak geçişi sonrasında tüm fiyat span'leri çapraz denetlendiğinde iki ses/ASR kaydında `"altı"` kelimesinin sayı (`6`) yerine üst sınır operatörü (`<`) sanılması tespit edilip düzeltilmiştir:
- `w8_d38_044` (`"beş bin altı bin arası..."`): `max_inclusive: False -> True` (`"altı bin"` sayısı, `"arası"` aralığı).
- `w8_d38_050` (`"altı yüz tl civarı..."`): `max_inclusive: False -> True` (`"altı yüz"` sayısı, `"civarı"` yumuşak hedef).

---

## 3. Manuel İncelenen `NOT` / `OR` / `conflict` / `unit` Etiket Düzeltmeleri (`9` Kayıt)

625 korpusta `min_inclusive`/`max_inclusive` eklenmesi dışında içerik veya şema düzeltmesi yapılan `9` kayıt ve gerekçeleri:

1. `seed-v1.jsonl` — `w7_019` (`"taba S beden deri erkek mont istemiyorum siyah olsun"`):
   - **Önce:** `intent_type="product_search"`, `"taba"` (`kahverengi`) pozitif `must`.
   - **Sonra:** `intent_type="ambiguous"`, `"taba"` span'i `polarity="negative", modality="must_not", relation_group="not_color_1"`, `confidence_note` eklendi.
   - **Gerekçe:** Bozuk karşıtlık/kapsam (`"taba ... deri erkek mont istemiyorum siyah olsun"`); `taba` pozitif filtre sayılmamalı ve bozuk cümle kesin `product_search` gibi etiketlenmemelidir.
2. `seed-v1.jsonl` — `w7_231` (`"ucuz şık bir mont öner bütçem belirsiz"`):
   - **Önce:** `has_conflict=True`, `intent_type="ambiguous"`.
   - **Sonra:** `has_conflict=False`, `intent_type="ambiguous"`.
   - **Gerekçe:** Çelişki değil belirsiz/açık uçlu bütçe beyanıdır; gerçek çelişki metriğini şişirmemesi için düzeltildi.
3. `round2.jsonl` — `w8_d37_043` (`"kırmızı ve sarı istemiyorum ama siyah veya lacivert M erkek mont olsun"`):
   - **Önce:** Negatif `"sarı"` (`not_color_1`) span'i eksikti.
   - **Sonra:** `"sarı"` (`sari`, `polarity="negative"`, `modality="must_not"`, `relation_group="not_color_1"`) eklendi.
   - **Gerekçe:** Koordineli `ve ... istemiyorum` kapsamındaki eksik negatif etiket tamamlandı.
4. `round2.jsonl` — `w8_d37_095` (`"45 dB den sessiz olmayan yok 48 dB altında robot süpürge 15000 TL"`):
   - **Önce:** `intent_type="product_search"`, çıplak `15000 TL` notsuz.
   - **Sonra:** `intent_type="ambiguous"`, `15000 TL` span'ine self-correction kapsam notu eklendi (`48 dB` korundu, bozuk öneke tek uydurma anlam eklenmedi).
   - **Gerekçe:** Öndeki `"yok"` öz-düzeltme kalıbı belirsizlik taşır.
5. `round2.jsonl` — `w8_d37_103` (`"S ve XL beden ikisi birden tek mont erkek siyah"`):
   - **Önce:** Record düzeyinde `category_key="erkek_mont"` olmasına rağmen `"mont"` span'i atlanmıştı.
   - **Sonra:** `"mont"` (`category: "erkek_mont"`, `[31:35]`) span'i eklendi.
   - **Gerekçe:** Mevcut `category_key="erkek_mont"` ile span tutarlılığı sağlandı.
6. **Birim (`unit`) yazım standardizasyonu (`4` kayıt, `5` span):**
   - `natural-v2.jsonl` `w8_d36_043`: `"16 gb"` -> `"16 GB"`
   - `natural-v2.jsonl` `w8_d36_054`: `"512 gb"` -> `"512 GB"`
   - `natural-v2.jsonl` `w8_d36_110`: `"8000 mah"` -> `"8000 mAh"`, `"11 inc"` -> `"11 inç"`
   - `annotations/asr.jsonl` `w8_d38_056`: `"16 gb"` -> `"16 GB"`

---

## 4. Span Temelli Tutarsızlık Listesi (`İlişki / Birim / Model / Kategori`)

Etiketlerin ve ontolojinin bir sonraki veri/ML hazırlığı (S05) öncesi çözmesi gereken tespit edilmiş tutarsızlıklar (veriyi parser'a uydurmak için sessizce değiştirilmedi):

1. **`model` Etiketi Standardizasyon Eksikliği (`33` benzersiz değer, `47` span):**
   - Büyük/küçük harf tutarsızlıkları: `ThinkPad` (`w8_d36_044`) vs `thinkpad` (`w8_d36_043`), `note 13 pro` (`w8_d36_054`) vs `Note 13` (`w8_d36_052`).
   - Marka öneki tutarsızlıkları: `Galaxy S24` vs `S24` (`w8_d38_027`), `Apple iPhone 15` (`surface="15"` veya `surface="iPhone 15"`), ASR `"on üç"` -> `iPhone 13` vs `"13"` -> `iPhone 13`.
   - Eksik model/uzantı örneği: `w7_080` (`MacBook Pro M3`), `w8_d38_083` (`ayfon on beş pro kırılmaz cam` üzerinde aksesuar modeli etiketlenmemiş).
2. **`mont` Uzun Kuyruk Kategorisi vs `category_key: null` Asimetrisi (`8` kayıt):**
   - `ontology.v1.yaml` uzun kuyrukta `mont` düğümü tanımlı iken cinsiyetsiz mont/kaban sorguları (`w7_216`, `w7_231`, `w7_232`, `w8_d36_142`, `w8_d36_143`, `w8_d36_144`, `w8_d37_111`, `w8_d38_075`) `category_key: null` ile bırakılmıştır.
3. **`gender` vs Bileşik Kategori Örtüşmesi (`39` kayıt):**
   - `kadin_mont` ve `cocuk_mont` (`33` kayıt) çakışmayan span kuralı (`validate_annotations.py`) gereği ayrı `gender` span'i taşımazken, `M0` çalışma zamanında `test_audit_regressions.py` gereği `kadin`/`cocuk` cinsiyet düğümü de üretir. Buna karşılık `erkek` kelimesinin `"mont"`tan ayrı geçtiği `6` `erkek_mont` kaydında (`w7_015`, `w7_017`, `w8_d36_005`, `w8_d36_007`, `w8_d37_035`, `w8_d37_103`) ayrı `gender: erkek` span'i yer alır. S05 öncesinde tek bir bileşik-kategori/cinsiyet kuralı dondurulmalıdır.
4. **`golden/seed.jsonl` Eski `"bütçe"` Etiket Konvansiyonu (`2` kayıt: `g081`, `g212`):**
   - `golden/seed.jsonl` içinde `"bütçe 22000"` (`g081`) ve `"bütçem 4 bin"` (`g212`) W4'ten kalma `required: true` beklerken, `625` korpusun tamamı (`w7_020`, `w8_d36_001`, `w8_d36_040`, `w8_d36_055`, `w8_d37_085`) ve S01 güvenlik kuralı bare bütçe beyanlarını yumuşak (`should`, `required=False`) kabul etmektedir (yanlış pozitif zorunlu fiyat filtresini sıfırlamak için). `eval_m0_golden` bu haliyle bile `0.9847 >= 0.98` ile geçmektedir; golden dosyasına dokunulmamıştır.
5. **`unit` ve `material` Negatif Temsil Farkı (`M0` vs Altın Şema):**
   - Altın etiketler `field="unit"` ve `field="material"` kullanırken `M0` bunları `SearchCriterionNode(field="attribute", unit=...)` olarak taşır. `evaluate.py` S01'de tüm `7` ontoloji malzemesini (`deri`, `pamuk`, `celik`, `paslanmaz_celik`, `kumas`, `plastik`, `teflon`) tek kümede eşleyecek şekilde hizalanmıştır.
6. **Örtük Kategori Kaydında Span Yokluğu (`1` kayıt):**
   - `w8_d38_065` (`"şey 2500 ile 3500 arası filan nike veya adidas siyah 42 numara"`) record düzeyinde `category_key="spor_ayakkabi"` taşır ancak metinde ayakkabı/bot ayrımını kuracak açık ürün ismi yoktur.

---

## 5. S01 Kritik Kural Revizyonları (`M0`)

Geliştirme ve bağımsız kabul denetiminde tespit edilip deterministik `M0` kurallarında düzeltilen kök nedenler ([test_s01_critical_rules.py](file:///c:/Users/duran/Desktop/HEH/backend/tests/unit/test_s01_critical_rules.py) ile kilitlenmiştir):

1. [numbers.py](file:///c:/Users/duran/Desktop/HEH/backend/src/heh_api/infrastructure/nlp/rules/numbers.py):
   - Türkçe kelime sayı parçalama (`_segment_turkish_word_numbers`): `"15 + 128 GB"` ve `"beş bin miliamper"` sızıntılarını önler.
   - `_APPROX_DUAL_RANGE_PATTERN`: `"3 bin civarı"`, `"20 bin dolaylarında"`, `"bin beş yüz gibi"` ifadelerinin `"3..1000"` veya `"1000..500"` çelişkisine bölünmesini engeller.
   - `_UPPER_PRICE_PATTERN`: Sonekteki `"en fazla"` / `"en çok"` önüne sayı lookahead engeli koyarak `"en az X en çok Y"` aralıklarını ve `"en az 25000 en fazla 15000"` çelişkilerini doğru ayrıştırır; `"geçmeyen"`, `"aşmasın"`, `"üstüne çıkmasın"`, `"yukarı"`, `"altına"` operatörleri ve `"bütçe(m) X"` / `"yedi sekiz bin arası"` `should` modalitesi eklendi.
   - `_RANGE_PRICE_PATTERN`: `"1500 TL ile 3000 TL arası"` içinde sonda kalan `"arası"` kelime sızıntısını kapattı.
   - Fiyat `VE` / `VEYA` koruması: `"3500 altı veya 5000 arası"` gibi kısmi fiyat VEYA bağlaçlarında yanlış pozitif `must` fiyat filtresi üretilmesini engeller.
2. [asr_aliases.yaml](file:///c:/Users/duran/Desktop/HEH/backend/src/heh_api/infrastructure/nlp/rules/asr_aliases.yaml):
   - `"iks el beden"` (`xl beden`), `"eyrfrayır"` (`airfryer`), `"cipi es"` (`gps`), `"aypies"` (`ips`) ve uzun-kuyruk/vitrin marka fonetik kuralları (`filips`, `lojitek`, `roborok`, `kolambiya`, `andır armır`, `sıtenli`, `huaveyi`, `eyç pi`, `adidaz`, `la roş pozay`).
3. [entities.py](file:///c:/Users/duran/Desktop/HEH/backend/src/heh_api/infrastructure/nlp/rules/entities.py) & [aliases.v1.yaml](file:///c:/Users/duran/Desktop/HEH/backend/src/heh_api/data/ontology/aliases.v1.yaml):
   - Aksesuar tuzağı korumasının `80` karakter penceresiyle `"ayfon on beş pro kırılmaz cam ve siyah kılıf"` ve `"macbook pro 14 inç deri taşıma kılıfı"` örneklerini cihaz kategorisinden engellemesi.
   - Cinsiyetsiz kategorilerde (`laptop`, `termos`, `tablet`) sahte `gender` engellemesi; `42.5 değil 43 numara` kesirli ayakkabı numarası ve sözlü ayakkabı numaraları (`kırk iki numara`); `mavi` marka/renk ayrımı.
4. [logic.py](file:///c:/Users/duran/Desktop/HEH/backend/src/heh_api/infrastructure/nlp/rules/logic.py):
   - `"RGB ışık istemiyorum"` gibi yalın isim öbekli dışlamalar (`_OPTIONAL_SLOT_NOUN_PREFIX`), marka+model içi VEYA (`Huawei Matebook veya Asus`), `"yada"` ve bağlı post-negasyon/OR bağlaçlarının `unparsed` artıkta sahte `abstain` tetiklememesi.

---

## 6. Bağımsız S01 Kritik Kabul Dilimi Sonuçları (`72` Yeni Sorgu)

Geliştirme korpusundan (`625`) ve W4 golden kümesinden (`227`) bağımsız olarak sıfırdan oluşturulan [s01-acceptance.jsonl](file:///c:/Users/duran/Desktop/HEH/data/annotations/s01-acceptance.jsonl) üzerinde [evaluate_s01_acceptance.py](file:///c:/Users/duran/Desktop/HEH/backend/scripts/nlp/evaluate_s01_acceptance.py) sonuçları:

| Denetim / Kabul Ölçütü | Ölçülen | S01 Hedefi | Durum |
| :--- | ---: | ---: | :--- |
| Geliştirme + Golden Exact Metin Çakışması | `0` | `0` | `PASS` |
| Geliştirme + Golden İskelet (`Skeleton`) Çakışması | `0` | `0` | `PASS` |
| `template_family` Çakışması | `0` | `0` | `PASS` |
| Eksik Fiyat `min_inclusive` / `max_inclusive` | `0` | `0` | `PASS` |
| Yanlış Pozitif `must` Fiyat Filtresi (`prc` dahil) | `0` | `0` | `PASS` |
| Yanlış Pozitif `NOT -> Pozitif / Applied` Sızıntısı | `0` | `0` | `PASS` |
| Fiyat Miktar + Yön + Kesinlik + Zorunluluk Exact | `72/72` (`1.0000`) | `>= 0.98` | `PASS` |
| Negatif (`NOT`) Kapsam Exact | `19/19` (`1.0000`) | `>= 0.97` | `PASS` |
| `OR` Grubu Exact | `13/13` (`1.0000`) | `>= 0.95` | `PASS` |
| Çelişki & OOD Doğruluğu | `72/72` & `72/72` | Bilgi / Tam | `PASS` |

> [!IMPORTANT]
> Bağımsız 72 sorguluk dilimde ilk çalıştırmada `yedi sekiz bin arası` (yanlış pozitif `must` fiyatı) ve `3500 altı veya 5000 arası` (kısmi fiyat VEYA sızıntısı) olmak üzere `2` gerçek kural hatası yakalanmış; etiketler değiştirilmeden `numbers.py` kuralı düzeltilerek tam geçiş sağlanmıştır. Bu sonuç yalnızca **metin ve simüle ASR kuralları için yazılım/veri kapısı (`SOFTWARE_PASS`)** niteliğindedir; gerçek iOS/Android ses yakalama ve canlı Trendyol filtre davranışı **fiziksel cihaz/provider doğrulaması (`VERIFY_REQUIRED`)** bekler.
