# GATE-NLP-A — Week 7 (D31–D35) Ontology, AST & Annotation Freeze Report

- **Gate Name:** `Gate-NLP-A` (W7 / D31–D35 — Task Specification, Ontology & Typed AST Freeze, Handbook, Fail-Fast Validator, and 250-Sample Seed Corpus)
- **Date:** `2026-11-25`
- **Gate Status:** `PASS (Frozen v1 / 1.0.0)`

---

## 1. Frozen Deliverables Summary

- **D31 — Rule vs. ML Boundary & Error Taxonomy:**
  - [`docs/nlp/task-definition.md`](../nlp/task-definition.md) (`24` positive/negative boundary examples exceeding the `>= 20` requirement)
  - [`docs/nlp/error-taxonomy.md`](../nlp/error-taxonomy.md) (`10` severity-ranked Turkish CQU error classes from `P0-Critical` to `P2-Minor`)
- **D32 — Provider-Independent Ontology & Typed AST v2:**
  - [`backend/src/heh_api/domain/taxonomy.py`](../../backend/src/heh_api/domain/taxonomy.py) (`OntologyCatalogV1`: `5` showcase + `15` long-tail categories across `5` domains, `5` canonical size systems, `14` canonical units, `3` boolean operator specs)
  - [`backend/src/heh_api/data/ontology/ontology.v1.yaml`](../../backend/src/heh_api/data/ontology/ontology.v1.yaml) & [`ontology_loader.py`](../../backend/src/heh_api/infrastructure/nlp/ontology_loader.py)
  - [`backend/src/heh_api/data/ontology/aliases.v1.yaml`](../../backend/src/heh_api/data/ontology/aliases.v1.yaml) & [`entities.py`](../../backend/src/heh_api/infrastructure/nlp/rules/entities.py) aligned on `SizeSystemKey` (`termos`, `kahve_makinesi` -> `volume_capacity`)
  - [`backend/src/heh_api/domain/search_intent.py`](../../backend/src/heh_api/domain/search_intent.py) (`SearchIntentV2` `ontology_version`, `intent_type`, criterion `polarity`/`modality`/`explicit`/`span_start`/`span_end`/`unit`, strict `not_in` polarity + boolean group invariants)
  - [`backend/src/heh_api/infrastructure/nlp/rules/logic.py`](../../backend/src/heh_api/infrastructure/nlp/rules/logic.py) (runtime population of canonical ontology `unit`, `modality="should"` for vague bounds, `span_start`/`span_end`, and `intent_type`)
  - Synchronized contracts: [`frontend/src/api/generated.ts`](../../frontend/src/api/generated.ts), [`backend/src/heh_api/mappings/schema.json`](../../backend/src/heh_api/mappings/schema.json), [`docs/contracts/openapi.v1.json`](../contracts/openapi.v1.json)
- **D33 — Turkish CQU + STT Annotation Handbook:**
  - [`data/annotations/handbook.md`](../../data/annotations/handbook.md) (`34` worked guideline examples including W6 ASR corruptions, span slicing rules, right-to-left negation chaining, and the no-assumptions ban)
- **D34 — Fail-Fast Validator & Dataset Card:**
  - [`backend/scripts/nlp/validate_annotations.py`](../../backend/scripts/nlp/validate_annotations.py) (JSONL schema, `query[start:end] == surface`, overlap check, Turkish GSM/TCKN/email/IBAN/address PII check, normalized duplicate detection, ontology alignment)
  - [`docs/nlp/dataset-card.md`](../nlp/dataset-card.md)
- **D35 — Frozen 250-Sample Seed Corpus & Manifest:**
  - [`data/annotations/seed-v1.jsonl`](../../data/annotations/seed-v1.jsonl)
  - [`data/manifests/w7-seed-manifest.json`](../../data/manifests/w7-seed-manifest.json)
  - Regression unit suite: [`backend/tests/unit/test_w7_nlp_schema_and_validator.py`](../../backend/tests/unit/test_w7_nlp_schema_and_validator.py)

---

## 2. Frozen `seed-v1.jsonl` Distribution & Quality Metrics

- **SHA-256 (`seed-v1.jsonl`):** `fffd4d772708fcb2b8202019020c6be634940660e5197bbb886a51fc289acaa6`
- **Validator Result:** `valid = true`, `errors = []`
- **Total Records:** `250` (`template_family_count = 250`, zero normalized query duplicates, zero PII hits, zero span overlaps)

| Slice / Metric | Observed Count | Notes |
| :--- | ---: | :--- |
| Showcase Categories (`5`) | `147` | `erkek_mont` (`34`), `bluetooth_kulaklik` (`32`), `spor_ayakkabi` (`30`), `cep_telefonu` (`26`), `laptop` (`25`) |
| Long-Tail Categories (`15`) | `85` | Covers all `15` categories (`5–6` samples per category) across `apparel`, `footwear`, `electronics`, `home`, `cosmetics` |
| Uncategorized Non-OOD | `5` | Deliberate ambiguity / no-assumptions negative controls |
| Out-of-Domain (`__ood__`) | `13` | `intent_type="unsupported"`, `0` hallucinated criteria/spans |
| Voice / ASR Simulation (`asr_simulation`) | `35` | Brand phonetics (`nayk`, `cey bi el`, `şayomi`, `epıl`), spoken numbers/currencies (`iki buçuk bin`, `te le`), clothing letter sizes (`em`, `el`), units (`cigabayt`, `herz`, `miliamper`) |
| OR Groups (`any_of`) | `42` | Brand, color, and size disjunctions (`veya`, `ya da`, comma-OR) |
| Exclusions (`not` / `not_in`) | `46` | Brand, color, material, size, and unit exclusions (`olmasın`, `hariç`, `değil`, `dışında`, `istemiyorum`) |
| Contradictions / Ambiguous (`has_conflict`) | `12` | Conflicting sizes, self-contradicting brands/colors, inverted prices |

---

## 3. Observed Automated Gate Verification

- **Backend Formatter & Lint:** `uv run ruff format --check .` (`70` files), `uv run ruff check .` — `PASS`
- **Backend Strict Typechecking:** `uv run mypy src tests scripts` (`68` files) — `PASS`
- **Contract Parity:** `uv run python scripts/generate_contracts.py --check` (`openapi.v1.json`, `generated.ts`, `schema.json`) — `PASS`
- **Backend Unit Suite:** `uv run pytest -q` — **`83 passed, 4 deselected`** (integration tests excluded per default `addopts`) — `PASS`
- **M0 Golden Regression Benchmark (`227` queries):**
  - Critical Price F1: `1.0000` | Negation Exact Accuracy: `1.0000` | Zero Negation Leak: `True` | Overall Micro Field F1: `1.0000`
  - `/api/v1/search/parse` Zero-DB latency (`200` sequential `TestClient` calls): p50 `6.55 ms`, **p95 `8.13 ms`** (<= `200 ms`), p99 `9.68 ms`, max `10.81 ms` — `PASS`
- **Frontend Regression Check (`pnpm check`):** Prettier + ESLint (`0` warnings) + `tsc --noEmit` + Jest (**`19 / 19` suites, `81 / 81` tests**) — `PASS`

---

## 4. Known Backlog Carried Into Week 8 (`W8 / D36–D40`)

1. Expand curated `data/seed/*.jsonl`, `data/annotations/round2.jsonl` (`100+` complex `AND`/`OR`/`NOT`/Range examples), and `data/annotations/asr.jsonl` (`400–800+` total human-reviewed samples).
2. Incorporate real physical iOS & Android microphone transcripts once EAS Development Build hardware runs are recorded (currently `VERIFY_REQUIRED` from W6).
3. Implement `scripts/nlp/split_by_group.py` (`W8 D39`) using `template_family` + paraphrase normalization hashing so zero near-duplicate groups cross train/dev/test splits, and lock the frozen `W8` reference M0 benchmark (`scripts/nlp/evaluate.py`).
