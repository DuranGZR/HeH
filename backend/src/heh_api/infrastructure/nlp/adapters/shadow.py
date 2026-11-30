"""D53: user-facing M0 plus bounded, aggregate-only ONNX comparison."""

import logging
from time import monotonic

from heh_api.application.query_understanding import QueryUnderstandingResult
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.core.nlp_metrics import NLPMetrics, ShadowOutcome
from heh_api.domain.search_intent import PARSER_VERSION, InputSourceKind
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.logic import LogicAssemblyResult
from heh_api.services.shadow_process import ShadowFailure, ShadowProcess

_LOGGER = logging.getLogger(__name__)


class ShadowQueryUnderstandingAdapter:
    parser_version: str = PARSER_VERSION

    def __init__(
        self, worker: ShadowProcess, flags: NLPFeatureFlags, metrics: NLPMetrics | None = None
    ) -> None:
        self._worker = worker
        self._flags = flags
        self._rules = RuleBasedQueryUnderstandingAdapter()
        self._metrics = metrics if metrics is not None else NLPMetrics()

    def parse(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> LogicAssemblyResult:
        return self.analyze(raw_query, input_source=input_source).rules

    def analyze(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> QueryUnderstandingResult:
        rules = self._rules.parse(raw_query, input_source=input_source)
        if not self._flags.shadow_enabled:
            self._metrics.record("disabled")
            return QueryUnderstandingResult(rules)
        started = monotonic()
        try:
            comparison = self._worker.compare(raw_query, input_source)
        except ShadowFailure as exc:
            outcome: ShadowOutcome = "error"
            if str(exc) == "busy":
                outcome = "busy"
            elif str(exc) == "timeout":
                outcome = "timeout"
            elif str(exc) == "unavailable":
                outcome = "unavailable"
            if outcome != "busy":
                self._flags.disable()
            self._metrics.record(outcome, duration_ms=(monotonic() - started) * 1000)
            _LOGGER.info(
                "nlp_shadow_result", extra={"event": "nlp_shadow_result", "shadow_outcome": outcome}
            )
            return QueryUnderstandingResult(rules)
        if not self._flags.shadow_enabled:
            self._metrics.record("disabled")
            return QueryUnderstandingResult(rules)
        self._metrics.record(
            "compared", duration_ms=(monotonic() - started) * 1000, comparison=comparison
        )
        _LOGGER.info(
            "nlp_shadow_result",
            extra={
                "event": "nlp_shadow_result",
                "shadow_outcome": "compared",
                "duration_ms": round((monotonic() - started) * 1000, 2),
                "candidate_count": comparison.candidate_count,
                "review_count": comparison.review_count,
                "covered_count": comparison.covered_count,
            },
        )
        return QueryUnderstandingResult(rules, onnx_model_version=comparison.model_version)
