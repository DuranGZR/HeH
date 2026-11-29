# GATE-NLP-B — Development Corpus, Leakage Audit & M0 Reference Benchmark

- **Date (UTC):** `2026-11-29`
- **Parser / Ontology:** `1.1.1` / `1.1.0`
- **Gate Status:** `PASS` (`DATA INTEGRITY ONLY; not product approval`)
- **Product Release Gate:** `BLOCKED` — physical ASR/provider proof and independent critical-quality sign-off required.
- **Evaluation scope:** legacy price spans without inclusive flags do not measure `<` vs `<=`; full-record match is not recursive AST exact-match.
- **Independence:** this corpus is used for development; a fresh unseen acceptance set is required before release.
- **Total Validated Corpus Size:** `625` unique Turkish queries (count does not prove independent manual review)
- **Split Allocation (`70/15/15`):** `train=437`, `dev=94`, `test=94`
- **Locked Frozen Test SHA-256:** `48fe6e7cd4d0d6242517b3d65222a110699ce47484491511cf6b14e6d1d5e037`

> [!NOTE]
> **Voice/ASR Hardware Caveat (`VERIFY_REQUIRED`):** D38 voice/ASR queries (`data/annotations/asr.jsonl`) follow the documented W6 phonetic/vague-language error inventory (`asr-error-inventory.md`) rather than physical iPhone/Android hardware captures due to the Windows development environment.

## 1. Corpus Sources & Group-Split Leakage Audit (`D36–D39`)

| File | Records | SHA-256 (prefix) |
| :--- | ---: | :--- |
| `data/annotations/seed-v1.jsonl` | `250` | `76c73dafb63876ba...` |
| `data/seed/natural-v2.jsonl` | `165` | `4a34a8f6e34d3282...` |
| `data/annotations/round2.jsonl` | `120` | `8ce58d07c4e65fe9...` |
| `data/annotations/asr.jsonl` | `90` | `492da47c41ccee4b...` |

| Leakage / Integrity Check | Measured | Requirement | Status |
| :--- | ---: | :--- | :--- |
| Cross-Split `template_family` Overlap | `0` | `0` | `PASS` |
| Cross-Split Query Skeleton Overlap | `0` | `0` | `PASS` |
| W4 Golden Seed Overlap in `dev` / `test` | `0` | `0` | `PASS` |
| Cross-Split High-Jaccard (`>=0.85`) Pairs | `0` | `0` | `PASS` |
| Max Cross-Split Char-3gram Jaccard | `0.8235` | Informational | Info |
| Zero Negation -> Applied Filter Leak (`dev` + `test`) | `True` | `True` | `PASS` |

## 2. Frozen `M0` Reference Scores Across Splits (`train / dev / test`)

| Metric | `train` (`437`) | `dev` (`94`) | `test` (`94`) | Development `dev+test` (`188`) |
| :--- | ---: | ---: | ---: | ---: |
| All-Category Criterion F1 | 0.9938 | 0.9942 | 1.0000 | 0.9971 |
| Showcase Router `category_key` F1 | 0.9912 | 0.9897 | 1.0000 | 0.9949 |
| Price Bounds & Modality F1 | 0.9783 | 1.0000 | 1.0000 | 1.0000 |
| Brand F1 | 0.9934 | 0.9583 | 0.9924 | 0.9780 |
| Brand OR-Group F1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Color F1 | 0.9901 | 0.9846 | 0.9897 | 0.9868 |
| Size F1 | 0.9600 | 1.0000 | 0.8857 | 0.9385 |
| Gender F1 | 0.5915 | 0.7500 | 0.7200 | 0.7317 |
| Attribute F1 | 0.9961 | 0.9756 | 1.0000 | 0.9915 |
| Unit / Measurement F1 | 1.0000 | 0.9841 | 1.0000 | 0.9917 |
| Negation Micro F1 | 0.9643 | 0.6897 | 0.9143 | 0.8125 |
| Negation Exact Query Acc | 0.9863 | 0.9149 | 0.9681 | 0.9415 |
| Conflict Detection Acc | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Conflict Precision / Recall (positive class) | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| Conflict abstentions / labeled conflicts | 19/19 | 8/8 | 6/6 | 14/14 |
| OOD Detection Acc | 0.9931 | 1.0000 | 1.0000 | 1.0000 |
| OOD Precision / Recall (positive class) | 0.9565 / 0.9167 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| Labeled OOD queries | 24 | 5 | 5 | 10 |
| Material Recall (known ontology materials) | 1.0000 | 0.8750 | 1.0000 | 0.9167 |
| Model Recall (Unimplemented in M0) | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| **Core Supported Micro F1** | **0.9799** | **0.9724** | **0.9760** | **0.9743** |
| **Full Ontology Micro F1 (+Model/Mat)** | **0.9719** | **0.9634** | **0.9682** | **0.9658** |
| Evaluated Field Projection Exact Match | 0.8124 | 0.7872 | 0.8191 | 0.8032 |

Strict field/negation scores retain all mismatches, including contradictory labels. Safe abstention is reported separately and does not replace an exact match.
Positive-class precision/recall uses the actual labeled positive counts above; when there are no positives or predictions, the empty denominator convention is 1.0.

- **Zero-DB `/api/v1/search/parse` Latency (`dev`):** `p50=9.42 ms`, `p95=13.53 ms`, `max=26.74 ms`
- **Zero-DB `/api/v1/search/parse` Latency (`test`):** `p50=9.82 ms`, `p95=11.88 ms`, `max=14.37 ms`

## 3. Development Slice Breakdown (`dev + test`, `188` Queries)

| Behavioral Slice | N | Core Micro F1 | Price F1 | Negation Exact | Conflict / OOD Acc |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `unseen_voice_asr` | `41` | 0.9701 | 1.0000 | 0.9268 | 1.0000 |
| `unseen_or_logic` | `32` | 0.9976 | 1.0000 | 1.0000 | 1.0000 |
| `unseen_not_negation` | `32` | 0.9176 | 1.0000 | 0.6562 | 1.0000 |
| `unseen_long_tail` | `76` | 0.9588 | 1.0000 | 0.9211 | 1.0000 |
| `unseen_conflict` | `14` | 0.6000 | 1.0000 | 0.2857 | 1.0000 |
| `unseen_ood` | `10` | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

## 4. Measured `M0` Error Breakdown on Development `dev + test`

| Error / Gap Category | Count (`dev+test`) | W9 (`M1/M2`) Target |
| :--- | ---: | :--- |
| `M0-GAP-MODEL (Unextracted Model Span -> W9 ML Candidate)` | `14` | Target for data-driven slot/OOD/boundary lift |
| `ERR-NEG-01 (Negation Scope)` | `11` | Target for data-driven slot/OOD/boundary lift |
| `ERR-PRC-02 (Unit Normalization)` | `1` | Target for data-driven slot/OOD/boundary lift |
| `M0-GAP-MATERIAL (Unmapped Material Span -> W9 ML Candidate)` | `1` | Target for data-driven slot/OOD/boundary lift |
| `ERR-ASR-01 (Voice / ASR Drift)` | `1` | Target for data-driven slot/OOD/boundary lift |

### Sample Development Mismatches (`test` Split Diagnostics)

- `w7_063` (Nike Air Max siyah 42 numara sneaker 5000 altı): model_missing=['Air Max']
- `w8_d36_032` (Nike Air Max siyah 42.5 değil 43 numara sneaker 5000 altı): model_missing=['Air Max']
- `w8_d36_046` (Huawei Matebook D16 gri 16 GB laptop 24 bin altında): model_missing=['Matebook D16']
- `w8_d36_051` (Apple iPhone 15 256 GB siyah cep telefonu 45000-58000 arası): model_missing=['iPhone 15']
- `w8_d36_053` (kamerası iyi 50 MP Samsung Galaxy S24 gri akıllı telefon 35 bin üstü): model_missing=['Galaxy S24']
- `w8_d36_057` (iPhone 13 128 GB beyaz telefon 30-37 bin TL arası): model_missing=['iPhone 13']
- `w8_d36_083` (Koton bordo bayan kaban L beden 2200 TL altı): genders=['kadin']!=[]
- `w8_d36_085` (Mavi taba bayan mont XS beden 3000 tl geçmesin): genders=['kadin']!=[]
- `w8_d37_093` (en çok 1800 TL 7-8 yaş su geçirmez çocuk montu): genders=['cocuk']!=[]
- `w8_d37_103` (S ve XL beden ikisi birden tek mont erkek siyah): sizes=[]!=['s', 'xl']; genders=[]!=['erkek']
- `w8_d37_104` (38 numara ve 44 numara erkek spor ayakkabı): sizes=[]!=['38', '44']
- `w8_d37_116` (M ve XXL beden aynı tişört erkek koşu tişörtü): sizes=[]!=['m', 'xxl']
- `w8_d37_118` (5-6 yaş ve 13-14 yaş ikisi tek mont çocuk montu): sizes=[]!=['13-14 yas', '5-6 yas']; genders=['cocuk']!=[]
- `w8_d38_026` (epıl ayfon on üç değil on beş beyaz telefon kırk beş bin altı): neg=[]!=['model:iPhone 13']; model_missing=['iPhone 15']
- `w8_d38_041` (hani ne bileyim 4 bin lira civarı bej kadın mont M beden): genders=['kadin']!=[]
