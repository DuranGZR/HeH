# API ve Domain Sözleşmeleri (`D08`)

- **OpenAPI Şeması:** [openapi.v1.json](./openapi.v1.json) (`FastAPI` modellerinden deterministik üretilir)
- **Örnek AST & Çözümleme Fixtures:** [search-fixtures.v1.json](./search-fixtures.v1.json)
- **Mobil TypeScript Üretimi:** `frontend/src/api/generated.ts` ([generate_contracts.py](../../backend/scripts/generate_contracts.py))
- **Eşitleme Kapısı (CI):** `uv run python scripts/generate_contracts.py --check` (`backend-quality` içinde otomatik çalışır; uyumsuzluk halinde CI kırmızı döner).
