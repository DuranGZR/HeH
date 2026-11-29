# D29 — Türkçe STT / ASR Hata Envanteri ve Normalizasyon Kaydı

- **Tarih:** `2026-11-25`
- **Kaynak Sözlük:** [`backend/src/heh_api/infrastructure/nlp/rules/asr_aliases.yaml`](../../backend/src/heh_api/infrastructure/nlp/rules/asr_aliases.yaml) (`version: 1.0.0`)
- **Mekanizma:** Türkçe `NFC + İ->i / I->ı` dönüşümünden sonra kelime-sınırı korumalı regex kuralları uygulanır (`normalize.py`). Kullanıcının gördüğü metin (`raw_display`) bozulmaz; eşleştirme katmanı (`canonical_for_matching`) hangi `applied_asr_rules` ID'lerinin çalıştığını izlenebilir biçimde kaydeder.

## 1. Doğrulanmış ASR Bozulma Kategorileri (Birim Testli Başlangıç Envanteri)

| Kategori | Örnek Konuşma / ASR Çıktısı | Hedef Kanonik Biçim | Kural ID (`asr_aliases.yaml`) | Sınır / Güvenlik Notu |
| :--- | :--- | :--- | :--- | :--- |
| **Marka Fonetiği** | `"cey bi el"`, `"ce bi el"`, `"j b l"` | `jbl` | `asr_brand_jbl_*` | Yalnız kelime sınırında (`\b`); normal Türkçe kelimelere dokunmaz. |
| **Marka Fonetiği** | `"nayk"`, `"naykı"`, `"şayomi"`, `"epıl"`, `"ayfon"`, `"mekbuk"`, `"eyrpodz"` | `nike`, `xiaomi`, `apple`, `iphone`, `macbook`, `airpods` | `asr_brand_*` | `"samsun"` tek başına şehir adıyla çakışabileceğinden yalnızca `"samsunk"` veya `"samsun galaksi"` eşlenir. |
| **Marka Fonetiği** | `"soni"`, `"asüs"`, `"lenova"`, `"nort feys"`, `"ankır"`, `"skeçırs"` | `sony`, `asus`, `lenovo`, `the north face`, `anker`, `skechers` | `asr_brand_*` | İngilizce marka telaffuzlarının Türkçe STT çıktısına adaptasyonu. |
| **Sayı & Fiyat Kalıpları** | `"iki buçuk bin"`, `"bir buçuk bin"`, `"üçbin"`, `"3bin"` | `2500`, `1500`, `üç bin`, `3 bin` | `asr_num_*` | Bitişik `"üçbin"` / buçuklu tutarlar `numbers.py` Decimal sınır çıkarıcısına temiz beslenir. |
| **Para Birimi Kodlaması** | `"3000 te le altı"`, `"3000 t l"` | `3000 tl` | `asr_currency_spelled_tl` | STT harf harf okuduğunda `TL` birimini geri kazanır. |
| **Beden Fonetiği** | `"em beden"`, `"es beden"`, `"el beden"`, `"eks larç"`, `"dabul iks el"` | `m beden`, `s beden`, `l beden`, `xl`, `xxl` | `asr_size_*` | `"el beden"` yalnız yanında `beden` geçince eşlenir; `"el kremi"` vb. asla bozulmaz (`test_m0_normalize.py`). |
| **Birim Fonetiği** | `"16 cigabayt"`, `"1 terabayt"`, `"5000 miliamper"`, `"144 herz"` | `gb`, `tb`, `mah`, `hz` | `asr_unit_*` | Teknik ölçümlerin (`16 GB RAM`) fiyat filtresine sızması engellenir. |
| **Ürün / Özellik Bitişikleri** | `"blutut"`, `"kulaküstü"`, `"kulakiçi"`, `"sugeçirmez"`, `"gurultu engelleme"` | `bluetooth`, `kulak üstü`, `kulak içi`, `su geçirmez`, `gürültü engelleme` | `asr_phrase_*` | `aliases.v1.yaml` öznitelik eşleşmesiyle %100 hizalıdır. |

## 2. Mobil Katman Ayrımı (`Listening.tsx` + `VoiceEntry.tsx`)

- **Partial (`listening` / `stopping`):** `"Anlık (geçici)"` rozetiyle salt-okunur canlı akış olarak gösterilir; asla erken `/search/parse` isteği gönderilmez (1-RTT korunur).
- **Final (`transcribed`):** `"Son Transkript (Düzenlenebilir)"` `TextInput` alanı (`voice-transcript-input`) olarak açılır. İlk final gelişinde 1-RTT M0 çözümleme başlar; kullanıcı yanlış duyulan marka/sayıyı elle düzeltip `"Düzeltmeyi Ara"` veya `"Yeniden Söyle"` diyebilir.

## 3. Gerçek iOS & Android Cihaz ASR Gözlem Günlüğü (`VERIFY_REQUIRED` — W6/W7)

> Windows geliştirme ortamında fiziksel iPhone (`SFSpeechRecognizer`) / Android (`SpeechRecognizer`) mikrofon testi yapılamadığından aşağıdaki canlı gözlem tablosu EAS Development Build üzerinde doldurulup `W7 / D33–D38` (`asr.jsonl`) veri setine aktarılacaktır.

| Cihaz / OS | Dinlenen Türkçe İfade | Ham Cihaz Transkripti | Beklenen Niyet | Durum |
| :--- | :--- | :--- | :--- | :--- |
| `iPhone (SFSpeechRecognizer)` | `"3000 altı siyah M erkek mont"` | `_TBD_` | `erkek_mont, siyah, M, <=3000` | `VERIFY_REQUIRED` |
| `Android (com.google.android.as)` | `"Sony veya JBL bluetooth kulaklık 2500 altı"` | `_TBD_` | `bluetooth_kulaklik, Sony\|JBL, <=2500` | `VERIFY_REQUIRED` |
| `iPhone / Android (Arka Plan Gürültülü)` | `"Nike olmasın 42 numara spor ayakkabı"` | `_TBD_` | `spor_ayakkabi, 42, NOT Nike` | `VERIFY_REQUIRED` |
