# W3 Pre-NLP & Mobil Dikey Dilim Giriş Doğrulama Raporu (`D15`)

- **Tarih:** 2026-11-25 (W3 / D15)
- **Otomatik Doğrulama Kodu:** [test_w3_usability.py](../../backend/tests/unit/test_w3_usability.py), [searchFlow.test.tsx](../../frontend/tests/searchFlow.test.tsx), [test_url.py](../../backend/tests/unit/test_url.py), [test_mapping_schema.py](../../backend/tests/unit/test_mapping_schema.py)

---

## 1. 12 Senaryolu Kullanılabilirlik ve Link Çıktı Denetimi

| # | Doğal Türkçe Örnek | Rota Stratejisi | Uygulanan / Web Kanıtlı | Metin / Desteklenmeyen | Sonuç |
| :---: | :--- | :---: | :--- | :--- | :---: |
| 01 | `3000 altı erkek mont` | `/sr` | `wc=118`, `wg=2`, `prc=0-3000` | Yok (`none`) | **PASS** |
| 02 | `1000-4000 TL nike veya puma siyah 42 numara spor ayakkabı` | `/sr` | `wc=109`, `wb=44,160` OR, `wcl=14`, `vr=size|42`, `prc=1000-4000` | Yok (`none`) | **PASS** |
| 03 | `sony bluetooth kulaklık` | `-x-` path | `/sony-bluetooth-kulaklik-x-b795-c108626` | Yok (`none`) | **PASS** |
| 04 | `0-6000 sony veya jbl siyah bluetooth kulaklık` | `/sr` | `wc=108626`, `wb=795,102285` OR, `wcl=14`, `prc=0-6000` | Yok (`none`) | **PASS** |
| 05 | `20000-30000 lenovo veya asus laptop` | `/sr` | `wc=103108`, `wb=102323,101606` OR, `prc=20000-30000` | Yok (`none`) | **PASS** |
| 06 | `15000-40000 samsung veya apple siyah cep telefonu` | `/sr` | `wc=103498`, `wb=794,101470` OR, `wcl=14`, `prc=15000-40000` | Yok (`none`) | **PASS** |
| 07 | `2000 üstü nike olmasın 42 numara spor ayakkabı` | `/sr` | `wc=109`, `vr=size|42`, `prc=2000-*` | `nike olmasın` -> `UNSUPPORTED` | **PASS** |
| 08 | `3000 altı siyah olmasın erkek mont` | `/sr` | `wc=118`, `wg=2`, `prc=0-3000` | `siyah olmasın` -> `UNSUPPORTED` | **PASS** |
| 09 | `5000 altı ergonomik oyuncu koltuğu` | `/sr` | `prc=0-5000` (vitrin dışı fiyat) | `ergonomik oyuncu koltuğu` -> `QUERY_ONLY` (`q=`) | **PASS** |
| 10 | `kamp için termos 1 litre` | `/sr` | Yok | `q=kamp için termos 1 litre` -> `QUERY_ONLY` | **PASS** |
| 11 | `3000 altı mavi siyah m beden erkek mont` | `/sr` | `wc=118`, `wg=2`, `wb=43`, `wcl=14`, `vr=size|group-m`, `prc=0-3000` | Yok (`none`) | **PASS** |
| 12 | Edit `/resolve`: `3000 altı siyah m beden erkek mont` -> `M` kaldırılır | `/sr` | `vr` düşer; `wcl=14` ve `prc=0-3000` korunur | Kaldırılan chip geri dönmez | **PASS** |

* Tüm 12 senaryoda üretilen hiçbir filtre fiziksel mobil doğrulama tamamlanmadan `FILTER_VERIFIED` işaretlenmemiştir (`WEB_VERIFIED_PENDING_MOBILE`, `QUERY_ONLY`, `UNSUPPORTED`).
* UI katmanında (`searchFlow.test.tsx`) sahte `"Filtre uygulandı"` rozeti gösterilmediği, 1-RTT sonrası otomatik `/resolve` çağrılmadığı ve out-of-order stale yanıtların yok sayıldığı doğrulanmıştır.

---

## 2. W4 (`M0`) ve W5 (`Vertical Slice`) Giriş Kapısı Kontrol Listesi

- [x] **Domain AST & Modül Sınırı:** `SearchIntentV2` saf Pydantic katmanında; AST testi `domain/` içinde FastAPI/SQLAlchemy importu olmadığını doğrular.
- [x] **1-RTT & Zero-DB Kontratı:** `POST /search/parse` tek istekte AST + `LinkResolution` döner; `/resolve` yalnız edit'te çalışır; PostgreSQL kapalıyken `200 OK` döner; OpenAPI <-> `generated.ts` ve `mappings/schema.json` CI kapısıyla senkronizedir.
- [x] **URL & Expiry Güvenliği:** Host allowlist (`www.trendyol.com`), parametre allowlist, `-x-` segment regex'i ve `expires_at` dolumunda otomatik `UNKNOWN`/`QUERY_ONLY` düşüşü unit testle kanıtlıdır.
- [x] **Gizlilik Kapısı:** `nlp-data-policy.md` yürürlükte; `JsonRedactingFormatter` ham sorgu/token/DSN maskelemektedir.
- [ ] **Fiziksel Cihaz (`VERIFY_REQUIRED` — W5/W6 & W12):** Gerçek iPhone + Android dev build üzerinde Trendyol mobil geçişi ve canlı STT ses testi donanım aşamasında tamamlanacaktır.

**Kapı Sonucu: `PASS — W4 (D16–D20) BAŞLAYABİLİR.`**
