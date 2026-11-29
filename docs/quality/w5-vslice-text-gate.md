# GATE-VSLICE-TEXT Week 5 End-to-End Text Vertical Slice Report

- **Gate Status:** `PASS` (Automated Frontend VSlice + Live FastAPI 20-Scenario HTTP Matrix + Dual-OS Metro/Hermes Bundle Compilation; Physical/Simulator Maestro Spec Ready)
- **Date:** `2026-11-25`
- **Active Mapping Version:** `2026.11.25.1`

## 1. End-to-End Scope & Architecture Guarantees

1. **1-RTT Parse & Edit-Only `/resolve`:** Initial Turkish text search dispatches strictly one `/api/v1/search/parse` call (deduplicating concurrent identical requests, aborting stale in-flight signals via `AbortController`, and attaching `X-Request-ID` / `client_request_id`). Deletions, OR sub-option pruning, price edits, and undo restore call only `/api/v1/search/resolve`.
2. **AST Group Fidelity:** `criteriaAst.ts` + `CriteriaReview.tsx` keep `all_of` (`Ana Ölçütler (VE)`), `any_of` (`VEYA`), and `not` (`Hariç Tutulanlar (Desteklenmez)`) visually and structurally separated. Removing an OR sub-option shrinks `in` -> `eq` smoothly without ever leaking removed tokens into `q=` or `wb=`.
3. **Partial-Search Honesty & Redirect Safety:** `RedirectCTA.tsx` + `externalRedirect.ts` never display `"Filtre uygulandı"` for `WEB_VERIFIED_PENDING_MOBILE`, list excluded/query-only criteria clearly before user confirmation, use `"Kısmi aramayı aç"` when unsupported/critical criteria exist, block open-redirect/CRLF/disallowed hosts/params client-side, lock double taps (`"Açılıyor..."`), and fall back cleanly from deep link to HTTPS browser.

## 2. Quality & Build Verification Summary

| Check | Scope | Result |
| --- | --- | --- |
| Frontend Formatter / Lint / Types | `prettier --check`, `eslint . --max-warnings=0`, `tsc --noEmit` | `PASS` (0 errors, 0 warnings) |
| Frontend Jest / RNTL Suite | 14 suites including `d21`–`d25` | `14/14` suites, `60/60` tests `PASS` |
| Expo Native Config Introspection | `npx expo config --type introspect` (`ios` + `android`) | `EXPO_CONFIG_OK` |
| Expo Hermes Bundle Export (iOS) | `npx expo export --platform ios` | `PASS` (`1202 modules`, `2.7MB` `.hbc`) |
| Expo Hermes Bundle Export (Android) | `npx expo export --platform android` | `PASS` (`1345 modules`, `3MB` `.hbc`) |
| Backend Quality & Contracts | `ruff format --check`, `ruff check`, `mypy src tests scripts`, `generate_contracts.py --check` | `PASS` (66 formatted, 64 typed, parity OK) |
| Backend Unit & Fuzz Tests | `uv run pytest -q` (4 Postgres-marked integration tests deselected offline) | `76 passed` |
| Live FastAPI 20-Scenario HTTP E2E | `uvicorn heh_api.main:app` (`/parse`, `/resolve`, 422, 409, URL allowlist) | `20/20 PASS` (`p50=2.99ms`, `p95=18.89ms`, `max=47.27ms`) |

## 3. W5 Pre-Commit Audit Fixes Applied

- Supported Turkish `.` thousands separators without commas in `parseTurkishPriceDraft` (`"1.500"` -> `"1500"`).
- Synced `useSearchFlow` `redirectDepsRef` across renders via `useEffect`, added `openingRef` guard to edit mutations, and separated parse errors (`TextEntry`) from `/resolve` edit errors (`criteria-resolve-error` inside `CriteriaReview`).
- Reset stale `CriteriaReview` inline price editor state when `resolution.url` changes or the edited chip is removed, and removed unused styles.
- Aligned `MockSearchTransport` starter prompt size extraction (`/\bm\b/`) with M0 NLP rules.

## 4. Maestro / Physical OS Execution Note

- Declarative Maestro flow is checked in at `frontend/e2e/search-text.yaml` targeting exact app `testID`s (`home-text-button`, `text-prompt-chip-1`, `text-search-submit`, `criteria-review-panel`, `remove-or-option-brand-or-1-jbl`, `edit-price-price-1`, `remove-criterion-brand-not-1`, `open-trendyol-cta`).
- Current Windows host has neither `maestro`/`adb` installed nor macOS/Xcode for iOS Simulator runtime; both OS JS/Hermes bundles compile cleanly and automated E2E coverage passes 20/20 scenarios in Jest and against live FastAPI. Live interactive device replay is queued for EAS/device runner execution alongside W6 hardware STT verification.
