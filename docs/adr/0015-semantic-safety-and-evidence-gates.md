# ADR-0015 — Anlamı koruma, dürüst fallback ve ayrı kabul kapıları

- Tarih: 25.11.2026
- Durum: Accepted (yazılım kararı); fiziksel cihaz ve ürün kabulü bekler.
- Yetkili yürütme belgesi: `HEH_MASTER_PLAN_V2_NLP.txt`, yeniden etkinleştirilen W1–W18 / D01–D90 planı.
- 29.11.2026: S00–S12 yürütme planı kullanıcı talebiyle iptal edildi. Bu ADR'deki uygulanmış semantik/güvenlik kararları korunur.

## Problem

Geçen birim testleri, bazı Türkçe ifadelerin ters marka filtresine dönüşmesini,
belirtilmeyen erkek cinsiyetinin eklenmesini ve fiyat sınırlarının yuvarlanmasını
engellemiyordu. Negatif sızıntı ölçümü yalnız parser'ın kendi negatiflerini kontrol
ettiğinden baştan yanlış pozitif yorumlanan koşulları kaçırıyordu.

## Karar

- M0/ontoloji 1.1.0: genel mont ayrı uzun kuyruk kategorisi; açık erkek ipucu olmadan erkek filtresi yok.
- Tanınmayan anlamlı metin `unparsed` kriteri ve uyarıyla korunur. Silme sırasında tam değer kullanılır.
- Desteklenmeyen karma OR/kategori kapsamı, yorumlanmış kesin filtre gibi sunulmaz.
  Ayrı marka AND koşulları `wb` OR parametresine dönüştürülmez.
- Belirsizlik ve gerçek çelişki ayrı tutulur; her ikisi de kesin filtrelemeyi durdurabilir.
- Yalnız tam lira, dahil ve zorunlu fiyat aralıkları mevcut kanıtlı `prc` biçimine aktarılır.
  Hariç/ondalıklı sınır UNSUPPORTED; yaklaşık fiyat QUERY_ONLY; sessiz yuvarlama yok.
- Fiyatın büyüklüğü, ondalık basamakları ve boş aralıkları doğrulanır.
- Span koordinatları açıkça `normalized_query` üzerindedir; orijinal metin offset'i iddiası yoktur.
- Fiyat kanıtı da snapshot'tadır. Eksik veya geçmiş expiry aktif kanıt sayılmaz.
  Snapshot checksum'u kaynak bütünlüğünü denetler; dijital imza/üçüncü taraf doğrulaması değildir.
- HTTP istemci zaman aşımı ve iptali header + body tüketiminin tamamını kapsar.
- Uygulanmamış shadow/hybrid modları aktifmiş gibi raporlanmak yerine config'te reddedilir.
- Veri bütünlüğü PASS, benchmark çıktısı ve ürün yayın kabulü ayrı sonuçlardır.

## Veri geçişi ve bedel

19 golden sorgunun belirtilmemiş cinsiyeti erkek diye etiketlemesi düzeltildi.
Eski dosya `backend/tests/golden/seed.v1.0.jsonl` içinde korunur; sorgular değiştirilmez.
Anotasyona eklenen nullable dahil/hariç alanları nedeniyle canonical split kilidi
1.1.0'a geçti; eski manifest `data/manifests/archive/splits-v1.0.json` içindedir.
625 korpus satırı bu değişiklikte yeniden etiketlenmiş sayılmaz.

Bu korpus ve hataları geliştirme sırasında görüldü. Yeni sonuçlar bağımsız
genelleme kanıtı değildir. Legacy fiyat etiketlerinde boş kesinlik bilgisi,
kesinlik doğruluğu ölçülmüş gibi değerlendirilmez.

Dar provider sözleşmesi bazı yaygın sorguları kısmi aramaya düşürür. Bu bilinçli
bedel, kullanıcının sınırını değiştirip uygulandı demekten daha güvenilirdir.
Genişletme yalnız yeni provider kanıtı ve regresyonlarla yapılır.

## Doğrulama ve geri dönüş

- `backend/tests/unit/test_semantic_safety.py`: uçtan uca hata ve güvenlik senaryoları.
- `frontend/tests/apiClient.test.ts`: geciken body, timeout ve iptal.
- `docs/quality/nlp-w8-gate.md`: güncel kalite ve eksikler; ürün kapısı BLOCKED.
- Mapping süreleri test tarihinden 7 gün sonrasına atanmıştır; yeniden test yapılmış sayılmaz.
- Geri dönüş, yanlış pozitif filtreleri yeniden açan kuralları etkinleştirmek değildir.
  Sorunlu mapping kapatılır; gerekiyorsa metin fallback'iyle çalışan güvenli sürüm kullanılır.
