# W11 / D55 — NLP serving kapısı ve ürün kararı

Tarih: 30.11.2026. **Yerel yazılım kapısı PASS; karar RULES_ONLY.**
Varsayılan ürün yolu M0'dır. Opt-in shadow yalnız inceleme içindir; aktif hybrid
rollout **NOT_APPROVED**. Bağımsız kalite artışı ve cihaz/provider kabulü olmadan
modelin aktif filtre üretmesi veya uygulamanın yayınlanması onaylanmış sayılmaz.

## Kapı kanıtı

| Kontrol | Sonuç ve kapsam |
| --- | --- |
| Kritik sayı/fiyat/negation ve güvenlik/failover regresyonları | Backend 315 unit test PASS; 4 PostgreSQL integration testi yerelde seçilmedi |
| Frontend ve sözleşme | 23 suite/113 test, Prettier/ESLint/TS ve OpenAPI parity PASS |
| Veri bütünlüğü | 437/94/94 üyelik, kaynak ve provider evidence kontrolleri PASS; gold/development etiketleri değiştirilmedi |
| M0 golden eşikleri | 227 geliştirme/regresyon sorgusu; price F1 0,984733 >=0,98; negation exact 1,0; negatif → pozitif filtre sızıntısı yok; overall field F1 0,997576 |
| Gerçek ONNX HTTP serving | 625/625 intent **ve provider çözümü, uyarılar, confidence state** M0 ile aynı; beklenen model kimliği doğrulandı |
| Yerel TCP p95 | Sequential 29,58ms, 8 istemci/64 burst 53,71ms; <=350ms |
| Canlı rules kapatma | Sonraki HTTP çağrısı 5,22ms, rules/null; health rules; worker cleanup PASS |
| Linux Docker serving smoke | Son imajda üç gerçek shadow HTTP sorgusu, M0 intent eşliği; UID 10001/read-only/network none, Torch/Transformers yok; test konteyneri kaldırıldı |
| ML aktif filtre kazancı | Kanıtlanmadı; D50 rules-only kararı korunur |

Kalıcı [D55 harness'i](../../backend/scripts/nlp/serving_gate.py) gerçek model ve
loopback TCP HTTP kullanır; gold benchmark, M0/provider kontratı, burst, aggregate
sayaç ve rollback koşullarını kontrol eder. Çıktı dosyasını üstüne yazmaz.
[Koşum JSON'u](w11-d55-serving.json), [D51](w11-d51-serving.md),
[D52](w11-d52-provenance.md), [D53](nlp-shadow.md), [D54](w11-d54-observability.md).

```powershell
Set-Location 'C:\Users\duran\Desktop\HEH\backend'
uv run --frozen --extra inference python -m scripts.nlp.serving_gate --bundle ..\ml\artifacts\d49-export-verified --output ..\docs\quality\w11-d55-serving-new-run.json
```

Artifact Git'te olmadığı için CI gerçek eğitilmiş modeli indirmez. CI küçük gerçek
ONNX graph ve fake process hata koşullarını, kontratları ve tüm unit testlerini
çalıştırır. Gerçek artifact yerel kanıtı ve uzak CI kabulü ayrı tutulur.

## Açık golden farkları ve bağımsız kabul

Golden sette **8 beklenti farkı** kalır. `g081`, `g212` bütçe ifadelerinde eski
etiket `required=true` isterken kabul edilmiş yaklaşık bütçe politikası
`required=false`/`should` üretir; tutar kaybı veya dahil/hariç sınır değişikliği
değildir. `g024`, `g028`, `g096`, `g097`, `g098`, `g177` etiketlerinin high
confidence beklentisine karşı sonuç review_required/abstain'dir. Bu rapor hepsini
exact-match PASS saymaz; mevcut eşik kabulü ve konservatif ürün politikası ayrıdır.
Etiketler parser çıktısıyla değiştirilmedi. İleride yapılacak etiket incelemesi
gerekçeli/sürümlü olmalıdır; bu maddeler bağımsız test sayılmaz.

625 geliştirme sorgusu, 227 golden ve daha önce kullanılan 72 regresyon sorgusu
geliştirmede görüldü. Hash/split kilidi bağımsız nihai NLP kabulünün yerine geçmez.
D47 semantik ve D48 kalibrasyon eşikleri kapalı; INT8 reddedilmiş kalır. Modelin
API'de çalışabiliyor olması fayda veya ürün kabulü değildir.

## Haftalık sonuç ve sınırlar

W11/D51–D55 serving/fallback/kontrat/izleme kapsamı, **kanıtlı M0 rules-only
seçeneğiyle** kapanır. D56 provider registry incelemesi sıradadır; fiziksel testler
kullanıcının kararıyla tüm kodlama sonundadır. W6/D38 ASR, bağımsız NLP,
canlı provider ve yayın kabulü açık; yayın kapısı **BLOCKED**.

Gecikme ölçümü Windows amd64 CPU ve yerel TCP/INFO log koşuludur; WAN/TLS veya
production kapasite/uzun süreli yük kanıtı değildir. Model kartındaki dağıtım
lisans/notice doğrulaması, canlı deploy/rollback ve harici alarm kabulü açık kalır.
Commit/PR/CI takip sonucu bu yerel ölçümü bağımsız kalite veya release onayına çevirmez.

Hafta sonu push/CI takibi: [PR #27](https://github.com/DuranGZR/HeH/pull/27).
İlk Linux typecheck koşumunda Windows-only subprocess sabitinin statik erişimi
reddedildi; platformda yoksa 0 kullanan erişimle düzeltildi. Linux ve Windows
Mypy kontrolleri birlikte çalıştırılır. Güncel uzak check sonuçları PR kaydındadır;
bu dosyadaki/JSON'lardaki yerel NOT_RUN alanları ilk yerel koşumun tarihsel durumudur.
