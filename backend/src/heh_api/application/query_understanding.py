"""Common parse contract; model review never grants filter authority."""

from dataclasses import dataclass
from typing import Literal, Protocol

from heh_api.domain.search_intent import InputSourceKind
from heh_api.infrastructure.nlp.hybrid.constraint_builder import HybridConstraintGraph
from heh_api.infrastructure.nlp.rules.logic import LogicAssemblyResult


@dataclass(frozen=True)
class QueryUnderstandingResult:
    rules: LogicAssemblyResult
    graph: HybridConstraintGraph | None = None
    fallback_reason: Literal["model_unavailable", "inference_error"] | None = None
    onnx_model_version: str | None = None


class QueryUnderstandingPort(Protocol):
    parser_version: str

    def parse(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> LogicAssemblyResult: ...

    def analyze(
        self, raw_query: str, *, input_source: InputSourceKind = "text"
    ) -> QueryUnderstandingResult: ...
