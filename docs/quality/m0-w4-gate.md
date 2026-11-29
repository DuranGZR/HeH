# GATE-M0 Week 4 Golden Benchmark Report

- **Gate Status:** `PASS`
- **Golden Dataset Size:** `227` curated Turkish queries

## Accuracy Metrics

| Metric | Measured | Threshold | Status |
| --- | ---: | ---: | --- |
| Critical Price F1 | 1.0000 | >= 0.98 | PASS |
| Negation Exact Accuracy | 1.0000 | >= 0.99 | PASS |
| Zero Negation -> Applied Filter Leak | True | True | PASS |
| Overall Micro Field F1 | 1.0000 | >= 0.90 | PASS |
| Category Criterion F1 | 1.0000 | - | Info |
| Brand F1 | 1.0000 | - | Info |
| Brand OR-Group F1 | 1.0000 | - | Info |
| Color F1 | 1.0000 | - | Info |
| Size F1 | 1.0000 | - | Info |
| Attribute F1 | 1.0000 | - | Info |
| Measurement F1 | 1.0000 | - | Info |
| Conflict Detection Accuracy | 1.0000 | - | Info |
| OOD Detection Accuracy | 1.0000 | - | Info |
| Confidence State Accuracy | 1.0000 | - | Info |

## Zero-DB `/api/v1/search/parse` HTTP Latency (200 sequential TestClient calls)

- p50: `6.37 ms`
- p95: `7.24 ms` (threshold `<= 200 ms`)
- p99: `7.68 ms`
- max: `8.58 ms`
