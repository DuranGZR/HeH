# W12 canlı web kanıtı

30.11.2026, UTC 05:11–05:23. [browser-observations.json](browser-observations.json)
Firecrawl'ın izole, Türkiye bölgesindeki masaüstü tarayıcısından 17 gözlem içerir.
Kullanıcının hesap çerezleri aktarılmadı; oturum açma, sepet veya satın alma işlemi
yapılmadı. Onboarding overlay'i kapatıldı; challenge/captcha çözülmedi.

Kanıt, seçili `[role=checkbox][aria-checked=true]` kontrollerinin accessible label,
value/id bilgileri ve fiyat input.value değeridir. Bazı ilk renk kayıtlarında
color_code yoktur; Siyah seçili kontrolü ve aynı query'nin wcl değeri birlikte
kayıtlıdır. Diğer gözlemlerde renk swatch'ının color-14 kodu da kaydedildi. Ürün
başlıkları veya sadece URL varlığı seçili filtre kanıtı sayılmadı. Screenshot
üretilmedi; kanıt biçimi canlı DOM kontrol durumudur.

İki Firecrawl session'ı da stop confirmation ile kapatıldı. Live-view/session
erişim token'ları kayda alınmadı. Fiziksel uygulama kaydı yoktur; tüm gözlemler
web-only ve mobile kabulü VERIFY_REQUIRED'dır. Önceki W1 kanıtı değiştirilmedi.

API paket kopyası `backend/src/heh_api/mappings/provider_evidence.v2.json`;
newline-normalized SHA256 eşliği CI'da doğrulanır. Mapping tarihleri gerçek ilgili
gözlemden alınır; TTL en çok yedi gün. Tarihlerin uzatılması yeni canlı gözlem
gerektirir. Host/scheme/param/facet injection fuzz testleri yereldir; bu testlerin
adversarial URL'leri canlı provider'a gönderilmedi.
