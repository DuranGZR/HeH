"""Review adapter with execution provenance; timed shadow serving remains a D53 gate."""

from typing import Literal

from heh_api.application.query_understanding import QueryUnderstandingResult
from heh_api.domain.search_intent import PARSER_VERSION, InputSourceKind
from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.logic import LogicAssemblyResult
from heh_api.services.model_registry import ModelRegistry, ModelUnavailableError

type AdapterMode = Literal["rules", "onnx", "hybrid", "shadow"]


class ONNXQueryUnderstandingAdapter:
    """All model modes are review-only until independent promotion gates pass."""

    parser_version: str = PARSER_VERSION

    def __init__(self, registry: ModelRegistry, *, mode: AdapterMode = "rules") -> None:
        if mode not in {"rules", "onnx", "hybrid", "shadow"}:
            raise ValueError("Unknown adapter mode")
        self._registry = registry
        self._mode = mode
        self._rules = RuleBasedQueryUnderstandingAdapter()

    def parse(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> LogicAssemblyResult:
        return self.analyze(raw_query, input_source=input_source).rules

    def analyze(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> QueryUnderstandingResult:
        rules = self._rules.parse(raw_query, input_source=input_source)
        if self._mode == "rules":
            return QueryUnderstandingResult(rules)
        try:
            runtime = self._registry.load()
        except ModelUnavailableError:
            return QueryUnderstandingResult(rules, fallback_reason="model_unavailable")
        try:
            batch = runtime.predict(rules.intent.normalized_query)
            if batch.checkpoint_sha256 != self._registry.definition.checkpoint_sha256:
                raise ValueError("Candidate checkpoint mismatch")
            graph = build_constraint_graph(raw_query, batch, input_source=input_source)
            if graph.rules != rules:
                raise ValueError("Candidate graph changed rules")
            return QueryUnderstandingResult(
                rules, graph, onnx_model_version=self._registry.definition.version
            )
        except Exception:
            return QueryUnderstandingResult(rules, fallback_reason="inference_error")
