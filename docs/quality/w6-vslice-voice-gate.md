# GATE-VSlice-Voice — Week 6 (D26–D30) Verification Report

- **Gate Name:** `Gate-VSlice-Voice` (D26–D30 — Mobile Speech Integration, Turkish ASR Normalization, and End-to-End Voice Vertical Slice)
- **Date:** `2026-11-25`
- **Automated / Bundle / Live FastAPI Status:** `PASS`
- **Physical Device / Maestro Run Status:** `VERIFY_REQUIRED` (Windows host without attached physical iPhone/Android devices, macOS/Xcode, `adb`, or `maestro` CLI)

---

## 1. Week 6 Deliverables Covered

- **D26 — Speech Service Abstraction & Session Lifecycle**
  - `frontend/src/services/speech/{types.ts,mockSpeechProvider.ts,stateMachine.ts,useSpeechSession.ts,expoSpeechAdapter.ts,index.ts}`
  - `frontend/.env.example`
  - Unit suites: `frontend/tests/d26SpeechService.test.tsx`, `frontend/tests/expoSpeechAdapter.test.ts`, `frontend/tests/speechStateMachine.test.ts`
  - Expo Go safe loading via `requireOptionalNativeModule`, `PERMISSION_SYNCED`, stop-grace timer handling, and `AppState` cleanup with `Linking.openSettings` fallback.
- **D27 — iOS Speech Recognition (`iosTaskHint: "search"` & Voice Entry UI)**
  - `frontend/src/features/search/components/VoiceEntry.tsx`, `frontend/app/search.tsx`, `frontend/src/features/search/index.ts`
  - Matrix & verification suite: `docs/quality/ios-speech-matrix.md`, `frontend/tests/d27IosSpeech.test.tsx`
- **D28 — Android `SpeechRecognizer` Service Discovery & Manifest Queries**
  - `frontend/app.config.ts` (`androidSpeechServicePackages` including `com.google.android.tts`)
  - Android `web_search` recognition intent + numeric `SpeechRecognizer` error code mapping
  - Matrix & verification suite: `docs/quality/android-speech-matrix.md`, `frontend/tests/d28AndroidSpeech.test.tsx`
- **D29 — Turkish ASR Alias Expansion & Listening Overlay**
  - `backend/src/heh_api/infrastructure/nlp/rules/{asr_aliases.yaml,normalize.py}` (`42` phonetic/numeric/size/commerce alias rules, including `bin(e|i|de|den)?` and `gürültü engelleyici`)
  - `frontend/src/features/search/components/Listening.tsx` (non-flickering partial transcript vs. editable final text separation)
  - Inventory & verification suite: `docs/nlp/asr-error-inventory.md`, `frontend/tests/d29ListeningAndAsr.test.tsx`
- **D30 — Voice Vertical Slice Gate & Maestro Flow**
  - `frontend/e2e/search-voice.yaml`
  - `frontend/tests/d30VSliceVoiceGate.test.tsx`
  - `docs/quality/w6-vslice-voice-gate.md` (this report)

---

## 2. Backward Audit Fixes Applied in W6

1. **Weak-Network `/parse` Retry in `VoiceEntry.tsx`**
   - Ensured `"Tekrar Dene"` (`voice-retry-parse-button`) remains actionable on `/parse` failure even when STT status is `"transcribed"`, and wired `onVoiceActivityStart={clearError}` so stale parse errors clear immediately on voice restart or manual text edit.
2. **ASR / Uppercase Exclusion Leak Guard in `TrendyolURLBuilder`**
   - Added `_strip_unsupported_negations(intent: SearchIntentV2) -> str` in `backend/src/heh_api/infrastructure/trendyol/url_builder.py` and wired it into `build_resolution` (`elif unsupported:`).
   - Prevents uppercase or ASR-normalized exclusion phrases (such as `"Nike olmasın"` or `"nayk olmasın"`) from leaking into Trendyol fallback `q=` queries when `not_in` criteria exist, and uses `"arama"` when no `category` or applied parameter exists to avoid empty-query failures.
   - Regression unit coverage added in `backend/tests/unit/test_m0_normalize.py`.

---

## 3. Observed Automated Verification Results

### 3.1 Frontend Quality & Dual-OS Bundle Build

- **Formatting, Lint, and Types:** `prettier --check`, `eslint . --max-warnings=0`, `tsc --noEmit` — `PASS`
- **Automated Test Suite (`jest --ci`):** `19 / 19` suites `PASS`, `81 / 81` tests `PASS`
- **Native Config Introspection (`npx expo config --type introspect --json`):** `EXPO_CONFIG_OK`
  - Verified iOS `NSMicrophoneUsageDescription` and `NSSpeechRecognitionUsageDescription`
  - Verified Android `RECORD_AUDIO` and `3` `<queries>` speech packages (including `com.google.android.tts`)
- **Dual-OS Production Hermes Export (`npx expo export --platform android --platform ios`):**
  - iOS bundle: `1210` modules, `2.7MB` `.hbc` — `PASS`
  - Android bundle: `1353` modules, `3MB` `.hbc` — `PASS`

### 3.2 Backend Quality, Golden Benchmark & Live Voice FastAPI Verification

- **Formatter (`uv run ruff format --check .`):** `66` files already formatted — `PASS`
- **Linter (`uv run ruff check .`):** All checks passed — `PASS`
- **Static Typing (`uv run mypy src tests scripts`):** `Success: no issues found in 64 source files` — `PASS`
- **Contract Parity (`uv run python scripts/generate_contracts.py --check`):** OpenAPI <-> TypeScript and `MappingSnapshot` schema parity verified — `PASS`
- **Unit Suite (`uv run pytest -q`):** `77 passed, 4 deselected, 1 warning in 8.38s` (integration specs excluded per default `pyproject.toml` addopts) — `PASS`
- **M0 Golden Benchmark (`uv run python scripts/eval_m0_golden.py`, `227` curated Turkish queries):**
  - Critical Price F1: `1.0000` (threshold `>= 0.98`) — `PASS`
  - Negation Exact Accuracy: `1.0000` (threshold `>= 0.99`) — `PASS`
  - Zero Negation -> Applied Filter Leak: `True` — `PASS`
  - Overall Micro Field F1: `1.0000` (threshold `>= 0.90`) — `PASS`
  - Category / Brand / Brand OR-Group / Color / Size / Attribute / Measurement F1 & Conflict / OOD / Confidence Accuracies: `1.0000` — `PASS`
  - Zero-DB `/api/v1/search/parse` HTTP Latency (`200` sequential `TestClient` calls): p50 `6.37 ms`, p95 `8.52 ms` (threshold `<= 200 ms`), p99 `9.92 ms`, max `11.41 ms` — `PASS`
- **Live Voice Vertical Slice FastAPI E2E:**
  - `8 / 8` voice transcript `/api/v1/search/parse` checks `PASS`
  - `1 / 1` editable-AST `/api/v1/search/resolve` check `PASS` (`9` total requests)
  - Latency: p50 `3.07 ms`, p95 `60.97 ms`, max `60.97 ms`
  - Confirmed zero negation leak (`"nayk"`, `"nike"`, `"olmas"`) in generated Trendyol fallback URL (`https://www.trendyol.com/sr?wc=118&wg=2&q=%C3%BC%C3%A7+bin+alt%C4%B1+l+beden+siyah+erkek+mont&wcl=14&prc=0-3000`).

---

## 4. Physical Device / Maestro Sign-Off (`VERIFY_REQUIRED`)

Run on an EAS Development Build (`expo-speech-recognition` native module present) on physical hardware:

1. **Maestro Flow (`frontend/e2e/search-voice.yaml`):**
   - Execute `maestro test frontend/e2e/search-voice.yaml` against iOS and Android development builds.
2. **iOS Hardware Verification (`docs/quality/ios-speech-matrix.md`):**
   - Verify microphone + speech permission modal prompt, iOS `search` task hint dictation, deny/revoked permission -> `Linking.openSettings` path, and `AppState` background cleanup.
3. **Android Hardware Verification (`docs/quality/android-speech-matrix.md`):**
   - Verify `<queries>` discovery for `com.google.android.tts` / Google speech packages, Android `web_search` intent dictation, numeric `SpeechRecognizer` error mapping recovery, and offline parse retry banner.
