<div align="center">

<br />

<img src="assets/readme/hero.svg" alt="HeH — Describe it. Keep the meaning. Find your search." width="100%" />

<br />

**Describe a product in Turkish. Review what was understood. Open a search that tells you which conditions could actually be applied.**

<p>
  <a href="#why-heh">Why HeH</a> ·
  <a href="#see-it-in-action">Gallery</a> ·
  <a href="#nlp-architecture">NLP Architecture</a> ·
  <a href="#model-training--experiments">Model Training</a> ·
  <a href="#engineering-decisions">Design Choices</a> ·
  <a href="#benchmarks--evaluation">Benchmarks</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="README.tr.md">Türkçe</a>
</p>

[![CI](https://github.com/DuranGZR/HeH/actions/workflows/ci.yml/badge.svg)](https://github.com/DuranGZR/HeH/actions/workflows/ci.yml)
[![Security](https://github.com/DuranGZR/HeH/actions/workflows/security.yml/badge.svg)](https://github.com/DuranGZR/HeH/actions/workflows/security.yml)

<sub>Turkish NLP · DistilBERTurk / BERTurk · ONNX Runtime · FastAPI · Expo SDK 58 · React Native 0.88</sub>

</div>

---

## Why HeH?

“3000 TL altında siyah mont, deri olmasın” means **a black coat under TRY 3,000, excluding leather**. That sentence contains a product category, a color, an exclusive price boundary, and a negative condition. Flattening it into keywords loses the relationships that make the request useful.

**HeH is a Turkish natural-language product-search assistant** built around that problem. Its NLP pipeline extracts a typed, editable search intent, then checks which conditions the search provider can represent. The user sees applied filters, text-only criteria, and unsupported conditions before opening a Trendyol search.

The engineering focus is **preserving meaning across language understanding, structured intent, and provider capabilities**. Recognizing a condition does not establish that a marketplace filter can enforce it.

### Core capabilities

- **Turkish query understanding:** Locale-aware normalization, price expressions, entity extraction, negation, and AND/OR groups.
- **Targeted clarification:** Ambiguous requests receive one actionable question; provider limits remain classified as partial in the API contract.
- **Explainable, editable output:** Typed criteria with provenance, available source spans, explicit review states, and a separate resolution result.
- **Actual ML experiments:** Linear baselines, DistilBERTurk and BERTurk fine-tuning, BIO alignment, evaluation, calibration experiments, and ONNX export.
- **Controlled model serving:** Optional, isolated ONNX shadow inference with pinned artifacts, a bounded deadline, and deterministic fallback.
- **Mobile search flow:** Text or device speech recognition, light/dark themes, local history, and native widget integration code.

**Current default: M0 rules produce product criteria.** Trained transformer models have not been promoted to active filter generation. HeH is independent of Trendyol; it builds search links, does not scrape product listings, and does not maintain a product catalog.

## Brand identity

HeH follows the reference’s **black (`#000000`), white (`#FFFFFF`) and light gray (`#F2F2F2`)** palette. The icon uses the lowercase **heh.** wordmark; the product name remains **HeH**.

<table>
  <tr>
    <td align="center"><img src="frontend/assets/brand/HeH-app-icon-mono-v2.png" alt="HeH light icon: white wordmark on black" width="150" /><br /><strong>Light</strong> · Black / White</td>
    <td align="center"><img src="frontend/assets/brand/HeH-app-icon-inverse-v2.png" alt="HeH dark icon: black wordmark on white" width="150" /><br /><strong>Dark</strong> · White / Black</td>
  </tr>
</table>

The approved designs are configured as the app icon, with light/dark variants on iOS. Native home-screen appearance still requires device verification.

## See it in action

<table>
  <tr>
    <td align="center"><strong>Choose voice or text</strong></td>
    <td align="center"><strong>Describe the product</strong></td>
    <td align="center"><strong>Review the meaning</strong></td>
  </tr>
  <tr>
    <td><img src="assets/readme/home-light.png" alt="HeH minimal voice home screen with text and voice controls" width="260" /></td>
    <td><img src="assets/readme/query-light.png" alt="Turkish query asking for a black coat up to TRY 3000 in size M" width="260" /></td>
    <td><img src="assets/readme/results-light.png" alt="Real M0 result with selected coat, inclusive price, color and size criteria" width="260" /></td>
  </tr>
</table>

1. **Describe.** Type a Turkish product request or start device speech recognition.
2. **Review.** Inspect the selected criteria. Unsupported conditions stay classified in the API contract and are omitted from the minimal results UI.
3. **Refine.** Edit or remove criteria; resolution runs without parsing the sentence again.
4. **Open.** Open the generated Trendyol search link.

<details>
<summary><strong>Dark theme</strong></summary>
<br />

<p align="center">
  <img src="assets/readme/home-dark.png" alt="HeH home screen in dark mode" width="260" />
  &nbsp;&nbsp;
  <img src="assets/readme/results-dark.png" alt="HeH minimal criteria screen in dark mode" width="260" />
</p>

</details>

_Captured from the real app's mobile-sized development web preview at 390 px wide on December 3, 2026. Home captures show the idle microphone; device STT is unavailable in this web preview. The results use the local FastAPI M0 parser. The local API responses were used unchanged. Screens are in Turkish and show the existing UI; they do not establish native speech or physical-device acceptance._

## NLP architecture

HeH separates **understanding a request** from **applying it to a provider**. A typed intermediate representation keeps language semantics available for inspection, editing, validation, and model comparison.

```mermaid
flowchart TD
    A["Turkish text / device STT transcript"] --> B["Normalization and ASR aliases"]
    B --> C["M0: entities, prices, NOT / OR"]
    C --> D["SearchIntentV2 · typed AST"]
    D --> E["Provider capabilities and evidence checks"]
    E --> F["Applied / text-only / unsupported"]
    F --> G["Editable criteria + user confirmation"]
    G --> H["Validated HTTPS search link"]
    B -. "optional shadow" .-> I["DistilBERTurk · ONNX FP32 · isolated worker"]
    I -. "comparison and review candidates" .-> J["No active filter authority"]
```

### 1. Preserve Turkish semantics

| Language feature              | Implementation approach                                                                                 |
| :---------------------------- | :------------------------------------------------------------------------------------------------------ |
| Turkish casing and Unicode    | Unicode normalization and locale-aware `İ → i`, `I → ı` conversion.                                     |
| Prices and numbers            | Structured monetary values, ranges, currency, and inclusive/exclusive boundaries.                       |
| Negation                      | Conditions such as “deri olmasın” retain `must_not` / `not_in` semantics.                               |
| Alternatives and conjunctions | `any_of`, `all_of`, and `not` logic groups preserve relationships between criteria.                     |
| Entities                      | Ontology and aliases cover category, brand, color, size, gender, material, attribute, and model fields. |
| Uncertainty                   | Unresolved conditions stay visible; `review_required` and `abstain` states support explicit review.     |

**“3000 TL altında” and “en fazla 3000 TL” have different boundaries.** The first excludes TRY 3,000; the second includes it. If the provider cannot express an exclusive bound faithfully, HeH reports the limitation instead of widening the requested range silently.

### 2. Represent intent explicitly

`SearchIntentV2` carries typed criteria, operators, values, polarity, modality, and provenance (`rule`, `ml_candidate`, or `user_edit`). Available source spans use Unicode codepoint offsets in `normalized_query`; some criteria have no positional span. Money is serialized as decimal strings.

This is an **abbreviated contract excerpt**, not a complete API response:

```json
{
  "field": "price",
  "operator": "lte",
  "value": {
    "min_amount": "0",
    "max_amount": "3000",
    "min_inclusive": true,
    "max_inclusive": false,
    "currency": "TRY"
  },
  "polarity": "positive",
  "modality": "must",
  "provenance": "rule"
}
```

The `lte` operator label alone does not describe the boundary: `max_inclusive: false` is part of the contract. Confidence scores are not presented as calibrated probabilities of correctness.

Source: [intent contract](backend/src/heh_api/domain/search_intent.py) · [Turkish rules](backend/src/heh_api/infrastructure/nlp/rules) · [ontology](backend/src/heh_api/data/ontology).

### 3. Resolve only what the provider supports

| Resolution output | Meaning                                                                |
| :---------------- | :--------------------------------------------------------------------- |
| `applied_filters` | Filters added to the URL under the current mapping and evidence rules. |
| `query_only`      | Criteria carried as search text, without a verified structured filter. |
| `unsupported`     | Understood conditions that cannot be safely enforced by the provider.  |

The captured example uses **an inclusive TRY 3000 ceiling, a black men’s coat and size M**. The minimal result screen shows selected criteria. The API separately classifies applied, text-only and unsupported conditions; an exclusion is never converted into a positive filter.

Provider mappings are versioned and hash-checked. Web evidence has a bounded validity period, and **web verification does not establish mobile-app filter acceptance**. Raw provider filter IDs supplied by the client are not trusted.

Source: [search service](backend/src/heh_api/application/search_service.py) · [URL builder](backend/src/heh_api/infrastructure/trendyol/url_builder.py) · [evidence checks](backend/src/heh_api/infrastructure/trendyol/evidence.py).

### 4. Clarify meaning before opening a link

`SearchGuidance` accompanies both parse and edit/resolve responses. It separates **ready**, **partial**, and **clarify** states: unsupported provider filters do not trigger an unnecessary language question, while unresolved meaning blocks the external-open action until the query is clarified.

| Request or edit | Result |
| :--- | :--- |
| `mont veya laptop` | Both categories remain visible; HeH asks which product type to search. |
| `en fazla üç bin lira civarı mont` | The approximate preference stays visible without becoming a hard `prc=0-3000` filter. |
| `Nike olmasın demiyorum` | The retracted exclusion is preserved as unresolved; HeH asks instead of inventing a brand constraint. |
| Remove color from an iPhone 15 Pro search | The explicit model criterion survives resolution; the removed color does not return. |

Technical comparisons use a typed `QuantityValue`: decimal amount, unit, feature identity, comparison operator, and inclusive/exclusive boundary. RAM, storage and weight stay separate; contradictory bounds request clarification. Numeric and spoken unit aliases share the same recognition/protection rules, so `120 hertz` does not leak into a TRY price.

The monitor profile now applies a live-web-verified **Samsung OR Dell + TRY 5,000–10,000** combination. **Minimum 120 Hz and NOT white remain unsupported in the API contract**; a single 120 Hz facet is not substituted for a minimum, and a positive color is not substituted for an exclusion.

Recognized prices stay in structured intent rather than polluting product keywords. Recognized model identifiers participate in the same OR, NOT, and contradiction handling as other entities. Identifier coverage is limited; this is a deterministic clarification flow, not a general conversational model.

Source: [guidance policy](backend/src/heh_api/domain/search_guidance.py) · [UI integration](frontend/src/features/search/components/CriteriaReview.tsx) · [semantic regressions](backend/tests/unit/test_nlp_composition_upgrade.py).

### 5. Combine filters with a visible keyword query

The same compiler builds text for initial parsing and subsequent edits. Verified facets stay in URL filters; positive features such as **IPS and USB-C** become clean keywords. `LinkResolution.search_text` exposes the exact q text and is validated against the URL. The The API distinguishes text search from verified filters. Unverified OR groups are not flattened into AND keywords; numeric bounds and exclusions remain visible when they cannot be enforced.

<p align="center"><img src="assets/readme/hybrid-keywords.png" alt="Real HeH UI showing ips usb-c as text search, alongside verified facets and unsupported conditions" width="300" /></p>

_Real development web UI with the local API, December 3, 2026. Selected keyword criteria are carried into the marketplace search query. Device acceptance and marketplace result relevance remain unverified._

Source: [query compiler](backend/src/heh_api/infrastructure/trendyol/url_builder.py) · [hybrid regressions](backend/tests/unit/test_search_text_compiler.py).

## Model training & experiments

Training lives in an isolated `ml/` environment with its own lockfile, model registry, alignment utilities, and evaluation tests. The API runtime does not include PyTorch or Transformers.

| Layer                    | Work completed                                                                       | Current role                                                        |
| :----------------------- | :----------------------------------------------------------------------------------- | :------------------------------------------------------------------ |
| **M0 · rules**           | Turkish normalization, entity/price extraction, logic groups, and safe resolution.   | Default source of product criteria.                                 |
| **M1 · linear baseline** | Character TF-IDF and logistic regression with three prediction heads.                | Offline reference experiment.                                       |
| **DistilBERTurk**        | Fine-tuned `dbmdz/distilbert-base-turkish-cased` with slot, category, and OOD heads. | Selected ONNX FP32 shadow candidate.                                |
| **BERTurk**              | Trained `dbmdz/bert-base-turkish-cased` and compared on the same split.              | Larger offline reference model.                                     |
| **Semantic matching**    | Multilingual MiniLM candidate-completion experiment.                                 | Automatic completion disabled: no safe development threshold found. |

### Training discipline

- **625 development queries**, split by group into **437 / 94 / 94** train/dev/test records, with fixed seed and recorded split identities.
- Character-span to subword alignment, **17 BIO slot labels**, and loss masking for special, continuation, and padding tokens.
- Joint slot extraction, **22-category** classification, and two-class out-of-distribution detection (**OOD**).
- Both transformers trained for **10 epochs**, batch size **8**, gradient accumulation **2**, learning rate **5e-5**.
- Checkpoint selection uses development metrics only. A full DistilBERTurk repeat matched checkpoint, learning-curve, and prediction hashes.

**All 625 records have been seen during project development.** Grouped splitting reduces leakage; it does not turn these results into final independent acceptance. Raw research data and trained weights are not distributed in this repository. A public checkout includes the tooling, not the private training corpus.

### ONNX export and bounded inference

FP32 export matched PyTorch span/category/OOD decisions on 625 raw and 625 normalized inputs. **INT8 failed the parity gate.** FP16 passed parity but was not selected because of its measured CPU memory cost.

Optional shadow serving uses:

- **SHA-256-pinned model, tokenizer, and manifest**, loaded in an isolated, prewarmed worker.
- A **120 ms worker deadline**; a busy worker falls back to M0 without building a query backlog.
- Worker shutdown on timeout/error, preserving deterministic M0 criteria. The deadline is not an end-to-end HTTP latency guarantee.
- Model mentions as comparison/review candidates. Models do not decide price boundaries, NOT/OR semantics, or provider filter IDs.
- No approved confidence threshold: calibration did not pass acceptance, so raw scores are not treated as probabilities.

Source: [ML setup](ml/README.md) · [training](ml/heh_nlp/train.py) · [alignment](ml/heh_nlp/prepare_tokens.py) · [ONNX export](ml/heh_nlp/export_onnx.py) · [worker lifecycle](backend/src/heh_api/services/shadow_process.py) · [model registry](ml/models/registry.json).

## Engineering decisions

| Problem                                                                       | Decision                                                                         | Practical effect                                                                  |
| :---------------------------------------------------------------------------- | :------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------- |
| A recognized phrase may have no enforceable marketplace filter.               | Separate `SearchIntentV2` from `LinkResolution`.                                 | Keep understood intent visible without inventing provider support.                |
| A boundary or negation can change meaning during URL generation.              | Preserve inclusivity and logic groups; explicitly report unsupported conditions. | Avoid silently broadening prices or leaking NOT conditions into positive filters. |
| A transformer can recover missed entities and introduce new false candidates. | Keep M0 authoritative; compare the trained model in opt-in shadow mode.          | Evaluate model behavior before granting it product authority.                     |
| Slow inference can retain work after a request has timed out.                 | Isolate the worker, bound execution, and terminate it on failure.                | Preserve fallback and prevent uncancelled model work from accumulating.           |
| Editing one criterion should not reinterpret the original sentence.           | Separate parse and resolve endpoints.                                            | Recompute links deterministically after user edits.                               |
| Guest search should work without an account or database.                      | Keep the core parse/resolve path database-independent.                           | Defer account-provider work without blocking guest search.                        |

## Benchmarks & evaluation

These are **recorded local development results through December 1, 2026**. Model training and concurrent-load results retain their original run dates. Models were not retrained while writing this README. Scores do not establish independent language accuracy, physical-device performance, or production capacity.

| Evaluation                      | Result                                                                                | Scope                                                                                          |
| :------------------------------ | :------------------------------------------------------------------------------------ | :--------------------------------------------------------------------------------------------- |
| M0 golden regression            | **227 queries**; price F1 **0.9847**, NOT exact **1.0**, negative-filter leaks **0**. | Curated development regression, not 100% row equality.                                         |
| DistilBERTurk strict slot F1    | **0.9472**                                                                            | 94-query development test split.                                                               |
| DistilBERTurk category macro F1 | **0.9762**                                                                            | Same split; not independent product acceptance.                                                |
| DistilBERTurk OOD macro F1      | **1.0**                                                                               | Only **5 OOD examples**; insufficient support for a general claim.                             |
| Rules parse / resolve p95       | **33.66 / 14.61 ms**                                                                  | Windows loopback; 8 concurrent clients, 64 requests per operation.                             |
| Shadow parse / resolve p95      | **54.69 / 21.32 ms**                                                                  | Same workload; only 10 of 64 parse requests ran model comparisons because the worker was busy. |

**Known weak slice:** model-name slot F1 is **0.625** on the same development test split. Recovering missed entities does not eliminate new false candidates or compensate for small evaluation support. M0 therefore retains active filter authority.

The latest local software gates passed **636 public + 14 private-data backend tests**, **38 frontend suites / 253 tests**, and **51 public + 3 private-data ML tests**. The preceding database acceptance included 8 disposable PostgreSQL integration tests; these were not rerun for the W17 changes, which do not modify database code. Public CI does not claim to have run private corpus checks. Raw experiment reports remain local and are not included in the public repository.

A separate developer-authored 22-query stress set exercised combined NOT/OR, decimal and spoken prices, conflicting bounds, and unsupported conditions. It exposed a negated price-range bug, first guarded by seven regression tests in parser **1.1.2** (current parser: **1.5.0**). All 22 corrected contract checks pass; this is a small synthetic regression result, not general NLP accuracy. Original expectations and correction reasons remain local.

The NLP composition upgrade adds **20 metamorphic checks** for equivalent Turkish casing, Unicode, spacing, price wording, and condition ordering. The semantic golden revision preserves the original file and changes only one justified expectation: excluding Galaxy S24 does not exclude every Samsung product.

On the unchanged **188-query development dev+test** split, current rules measure **0.9749 core field F1**, **0.9667 full measured field F1**, and **0.9468 negation exact accuracy**. Model-identifier precision / recall / F1 is **0.5000 / 0.3571 / 0.4167**, exposing limited coverage and annotation-boundary inconsistencies rather than hiding them. These field projections are not whole-intent or independent product accuracy. The evaluator now measures actual model predictions; prior zero-prediction logic and its historical report are preserved separately for review.

A separate **72-query compound challenge** covers **24 scenario families / 19 categories**, with conversational and Unicode/casing variants. All semantic checks pass; equivalent variants are not independent samples. Every scenario deliberately includes unsupported conditions or ambiguity: execution coverage is **60 partial / 12 clarify / 0 fully filtered links**. This distinguishes parser correctness from the still-missing ability to evaluate all requested conditions against live product data. HeH does not currently operate a live product catalogue.

## Architecture & tech stack

| Layer              | Choice                                                     | Responsibility                                                          |
| :----------------- | :--------------------------------------------------------- | :---------------------------------------------------------------------- |
| Mobile / web       | Expo SDK 58, React Native 0.88, TypeScript                 | Search UI, criterion editing, themes, native integrations.              |
| API and contract   | FastAPI, Pydantic                                          | Validated parse/resolve requests and typed intent/resolution responses. |
| Product NLP        | Deterministic Python rules, versioned ontology and aliases | Turkish semantics and active criterion generation.                      |
| Offline ML         | TF-IDF / logistic regression, Turkish transformer encoders | Training, alignment, comparison, calibration, export.                   |
| Optional inference | ONNX Runtime, tokenizers, NumPy                            | Isolated CPU shadow execution without the training stack.               |
| Local history      | SQLite on native; localStorage on web                      | Retention, opt-out, clearing, and replay.                               |
| Infrastructure     | Docker Compose, TLS proxy, GitHub Actions                  | Local/staging configuration, quality and security checks.               |

Device speech recognition supplies transcripts to the API. Final native results continue automatically; interrupted partial transcripts require review before parsing. Sessions allow up to 45 seconds for longer requests, subject to the native recognizer ending earlier. Contextual spoken model numbers such as `ayfon on beş` become `iPhone 15`; adjacent budgets and measurements are protected from that conversion. Core guest search requires no database or account. Native widget source exists for iOS and Android; physical-device acceptance remains pending.

## Quickstart

Use **Python 3.12+**, **uv**, and a Node version matching [frontend/.node-version](frontend/.node-version). The project pins **pnpm 12.10.1** in [frontend/package.json](frontend/package.json).

### 1. Configure the environment

| Public example                                                             | Local target                                     |
| :------------------------------------------------------------------------- | :----------------------------------------------- |
| [backend/.env.example](backend/.env.example)                               | `backend/.env`                                   |
| [frontend/.env.example](frontend/.env.example)                             | `frontend/.env`                                  |
| [infrastructure/.env.staging.example](infrastructure/.env.staging.example) | `infrastructure/.env.staging`, for staging only. |

Copy the backend and frontend examples to `.env` in their respective directories. Default rules/guest mode needs neither an identity provider nor a model bundle. Keep real environment files out of Git.

### 2. Start the backend

```sh
cd backend
uv sync --frozen --dev --extra inference
uv run python -m heh_api
```

### 3. Start the app in a second terminal

```sh
cd frontend
pnpm install --frozen-lockfile
pnpm start
```

Press `w` in Expo for the web preview. Native STT and widgets require an appropriate native development build. Set `EXPO_PUBLIC_HEH_API_URL` to an address reachable from your client: `http://127.0.0.1:8000` for same-machine web, or `http://10.0.2.2:8000` for the Android emulator. For a LAN device, configure a reachable host and development CORS origins together. Internal/release profiles require a real HTTPS API and disabled mock flags.

## API reference

| Endpoint                          | Purpose                                                                                 |
| :-------------------------------- | :-------------------------------------------------------------------------------------- |
| `POST /api/v1/search/parse`       | Parse text and return `SearchIntentV2` with initial `LinkResolution` in one round trip. |
| `POST /api/v1/search/resolve`     | Resolve an edited intent without rerunning NLP.                                         |
| `GET /api/v1/search/capabilities` | Read current versioned provider capabilities.                                           |

Example parse request:

```json
{
  "text": "3000 TL altında siyah mont, deri olmasın",
  "locale": "tr-TR",
  "input_source": "text"
}
```

The response includes `intent`, `resolution`, `warnings`, `confidence_state`, `parser_version`, `nlp_mode`, and `onnx_model_version`. A non-null model version reports executed inference, not active filter authority. Interactive local API documentation is available at `http://127.0.0.1:8000/docs`.

## Quality gates & project layout

From `backend/`:

```sh
uv run --extra inference ruff format --check .
uv run --extra inference ruff check .
uv run --extra inference mypy --platform linux src tests scripts
uv run --extra inference mypy --platform win32 src tests scripts
uv run --extra inference pytest -q
uv run python scripts/generate_contracts.py --check
uv run python -m scripts.check_repository
```

From `frontend/`: `pnpm check`. From `ml/`:

```sh
uv sync --frozen --extra training --extra export --dev
uv run --extra training --extra export pytest -q
```

Default tests require no private research corpus. Run `pytest -m private_data` separately only where that corpus is available. PostgreSQL integration tests require an explicitly designated, disposable **`heh_test_*`** database and `HEH_TEST_DATABASE_URL`.

```text
frontend/          Expo app, screens, speech, history, native widgets
backend/           FastAPI, intent contract, rules, provider resolution, shadow serving
ml/                Training, BIO alignment, evaluation, calibration, ONNX export
infrastructure/    Compose, staging, TLS proxy configuration
tests/fixtures/    Shared synthetic URL-security regression cases
assets/brand/      HeH logo concept
assets/readme/     Localized covers and real UI screenshots
.github/           Quality and security workflows
```

## Security, privacy & scope

- **Provider links:** HTTPS, host, path, and parameter validation with shared client/backend regression fixtures.
- **Input and logging:** Request-size/rate limits; application logs exclude raw query text, audio, tokens, and full query-bearing URLs.
- **Optional observability:** Backend Sentry is disabled without an explicit DSN; events use a sanitized field allowlist. NLP monitoring uses aggregate counters rather than query content.
- **Model integrity:** Hash-pinned artifacts; no weights in Git or the runtime image, and no online training during serving.
- **Publication boundary:** Plans, `AGENTS.md`, and root `docs/`, `data/`, and `evidence/` stay local. Real environment files, raw user/audio data, database dumps, and signing credentials stay out of Git/build uploads. Required runtime ontology/mapping sources remain versioned in the backend package.

## Development status

**Active development / pre-release.** Source and software gates are separate from device, provider, and release acceptance.

| Area                                  | Current status                                                                                 |
| :------------------------------------ | :--------------------------------------------------------------------------------------------- |
| M0 product NLP                        | Active default with rule and regression coverage.                                              |
| Transformers                          | Trained; DistilBERTurk ONNX FP32 is an opt-in shadow candidate.                                |
| Accounts / cloud sync                 | Disabled; replacement identity-provider selection and adapter migration are deferred.          |
| Native speech / widgets / performance | Source and software checks exist; real iOS/Android acceptance is pending.                      |
| Independent NLP acceptance            | Final evaluation separate from development data is pending.                                    |
| Internal distribution                 | Manual EAS `rc` preparation exists; signed APK/IPA and installation acceptance are incomplete. |

Software test results do not establish physical-device behavior, live-provider acceptance, live alert delivery, or release approval. Promoting the model to active filters and publishing the product remain separate acceptance decisions.
