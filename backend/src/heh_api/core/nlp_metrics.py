"""D54 process-local counters with fixed labels/buckets; no query or user identifiers."""

import logging
import math
import os
from threading import Lock
from time import monotonic
from typing import Any, Literal

from heh_api.domain.search_intent import PARSER_VERSION
from heh_api.services.model_registry import D50_FP32
from heh_api.services.shadow_worker import ShadowComparison

type ShadowOutcome = Literal[
    "compared", "busy", "timeout", "unavailable", "error", "disabled", "startup_unavailable"
]
_OUTCOMES = (
    "compared",
    "busy",
    "timeout",
    "unavailable",
    "error",
    "disabled",
    "startup_unavailable",
)
_BUCKETS = (5, 10, 25, 50, 100, 120)
_LOGGER = logging.getLogger(__name__)


class NLPMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._outcomes = dict.fromkeys(_OUTCOMES, 0)
        self._buckets = dict.fromkeys((*[str(value) for value in _BUCKETS], "+Inf"), 0)
        self._candidates = self._review = self._covered = self._samples = 0
        self._duration_sum = self._duration_max = 0.0
        self._updates = 0
        self._last_emitted_updates = 0
        self._last_emit = monotonic()

    def record(
        self,
        outcome: ShadowOutcome,
        *,
        duration_ms: float | None = None,
        comparison: ShadowComparison | None = None,
    ) -> None:
        if outcome not in self._outcomes:
            raise ValueError("Unknown shadow outcome")
        if duration_ms is not None and (not math.isfinite(duration_ms) or duration_ms < 0):
            raise ValueError("Invalid metric duration")
        if (outcome == "compared") != (comparison is not None):
            raise ValueError("Comparison metrics require a successful comparison")
        with self._lock:
            self._outcomes[outcome] += 1
            self._updates += 1
            if duration_ms is not None:
                self._samples += 1
                self._duration_sum += duration_ms
                self._duration_max = max(self._duration_max, duration_ms)
                for bound in _BUCKETS:
                    self._buckets[str(bound)] += int(duration_ms <= bound)
                self._buckets["+Inf"] += 1
            if comparison is not None:
                self._candidates += comparison.candidate_count
                self._review += comparison.review_count
                self._covered += comparison.covered_count
        self.flush()

    def _snapshot(self) -> dict[str, Any]:
        return {
            "process_id": os.getpid(),
            "candidate_model_version": D50_FP32.version,
            "parser_version": PARSER_VERSION,
            "manifest_sha256": D50_FP32.manifest_sha256,
            "outcomes": dict(self._outcomes),
            "duration_ms": {
                "count": self._samples,
                "sum": round(self._duration_sum, 3),
                "max": round(self._duration_max, 3),
                "cumulative_buckets_le": dict(self._buckets),
            },
            "candidates": self._candidates,
            "review": self._review,
            "covered_by_rule": self._covered,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot()

    def flush(self, *, force: bool = False) -> None:
        with self._lock:
            if self._updates == self._last_emitted_updates:
                return
            if not force and (
                self._updates - self._last_emitted_updates < 64
                and monotonic() - self._last_emit < 60
            ):
                return
            snapshot = self._snapshot()
            self._last_emitted_updates = self._updates
            self._last_emit = monotonic()
        _LOGGER.info(
            "nlp_shadow_metrics", extra={"event": "nlp_shadow_metrics", "shadow_metrics": snapshot}
        )
