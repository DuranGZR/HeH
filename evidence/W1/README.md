# W1 Kanıt Dizini (`evidence/W1`)

Bu klasör, Trendyol arama bağlantılarının gerçek tarayıcı ve cihaz üzerindeki davranışına ait doğrulanabilir kanıtları içerir (bot/scraping içermez; Git takibi dışındadır).

- `d02-url-observations.json`: W1 / D02 kapsamında 4 vitrin kategoride fiyat (`prc=`) ve rota kalıpları (`/sr` vs `-x-`) web doğrulama kayıtları (7 kayıt).
- `d02-laptop-prc-20000-30000.png`: `https://www.trendyol.com/sr?q=laptop&prc=20000-30000` ekran kanıtı.
- `d03-url-observations.json`: W1 / D03 kapsamında 5 vitrin kategoride (`bluetooth_kulaklik`, `erkek_mont`, `spor_ayakkabi`, `laptop`, `cep_telefonu`) tekli marka, çoklu marka `OR` (`wb=...%2C...`), renk (`wcl=`), beden (`vr=size|...`), kombine kalıcılık ve negatif dışlama (`UNSUPPORTED`) kanıt kayıtları (11 kayıt).
- `d03-kulaklik-sony-jbl-0-6000.png`: `https://www.trendyol.com/sr?wb=102285%2C795&wc=108626&prc=0-6000` taze yeniden yükleme ekran kanıtı.

Doğrulama komutu (`backend/` içinden):

```bash
uv run python scripts/verify_filter_matrix.py ../evidence/W1/d02-url-observations.json ../evidence/W1/d03-url-observations.json
```
