"""D46: bind untrusted ML mentions to an immutable rule graph without granting Boolean authority."""

from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from heh_api.domain.search_intent import InputSourceKind
from heh_api.infrastructure.nlp.rules.entities import extract_entities_and_category
from heh_api.infrastructure.nlp.rules.logic import LogicAssemblyResult, assemble_search_intent_ast
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0
from heh_api.infrastructure.nlp.rules.numbers import extract_price_and_units

CandidateField = Literal[
    "category", "brand", "color", "size", "gender", "material", "attribute", "model"
]
DecisionReason = Literal[
    "review_required",
    "covered_by_rule",
    "overlapping_candidates",
    "numeric_constraint",
    "word_boundary",
    "invalid_bio",
]


class SpanCandidate(BaseModel):
    """A mention is not a filter; canonical values, polarity and provider IDs are forbidden."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    field: CandidateField
    start: StrictInt = Field(ge=0)
    end: StrictInt = Field(gt=0)
    surface: str = Field(min_length=1, max_length=160)
    raw_score: float = Field(ge=0, le=1, allow_inf_nan=False)
    provenance: Literal["ml_candidate"] = "ml_candidate"


class CandidateBatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    query: str = Field(min_length=1, max_length=500)
    coordinate_space: Literal["normalized_query"]
    checkpoint_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    invalid_bio: StrictInt = Field(default=0, ge=0, le=500)
    spans: tuple[SpanCandidate, ...] = Field(max_length=64)

    @model_validator(mode="after")
    def validate_source_spans(self) -> "CandidateBatch":
        for span in self.spans:
            if not 0 <= span.start < span.end <= len(self.query):
                raise ValueError("Candidate bounds do not fit the declared source query")
            if self.query[span.start : span.end] != span.surface or not span.surface.strip():
                raise ValueError("Candidate surface does not match the declared source query")
        return self


@dataclass(frozen=True)
class CandidateDecision:
    candidate: SpanCandidate
    reason: DecisionReason


@dataclass(frozen=True)
class HybridConstraintGraph:
    """Rule predicates and unbound review mentions coexist; only rules carry logical edges."""

    rules: LogicAssemblyResult
    checkpoint_sha256: str
    decisions: tuple[CandidateDecision, ...]

    @property
    def review_candidates(self) -> tuple[SpanCandidate, ...]:
        return tuple(d.candidate for d in self.decisions if d.reason == "review_required")


def build_constraint_graph(
    raw_query: str, batch: CandidateBatch, *, input_source: InputSourceKind = "text"
) -> HybridConstraintGraph:
    norm = normalize_query_for_m0(raw_query)
    numbers = extract_price_and_units(norm)
    entities = extract_entities_and_category(norm, consumed_spans=numbers.entity_consumed_spans)
    rules = assemble_search_intent_ast(
        norm=norm, numbers=numbers, entities=entities, input_source=input_source
    )
    if batch.query != rules.intent.normalized_query:
        raise ValueError("ML candidates must refer to this rule graph's exact normalized query")
    spans = batch.spans
    duplicates = Counter((s.field, s.start, s.end) for s in spans)
    decisions = []
    for span in sorted(spans, key=lambda s: (s.start, s.end, s.field, s.raw_score)):
        reason: DecisionReason = "review_required"
        if batch.invalid_bio:
            reason = "invalid_bio"
        elif (
            any(span.start < end and span.end > start for start, end in numbers.consumed_spans)
            or any(span.start < m.end and span.end > m.start for m in numbers.measurements)
            or not any(char.isalpha() for char in span.surface)
        ):
            reason = "numeric_constraint"
        elif any(span.start < m.end and span.end > m.start for m in entities.mentions):
            reason = "covered_by_rule"
        elif (
            span.start > 0 and batch.query[span.start - 1].isalnum() and span.surface[0].isalnum()
        ) or (
            span.end < len(batch.query)
            and batch.query[span.end].isalnum()
            and span.surface[-1].isalnum()
        ):
            reason = "word_boundary"
        elif duplicates[span.field, span.start, span.end] > 1 or any(
            span != other and span.start < other.end and span.end > other.start for other in spans
        ):
            reason = "overlapping_candidates"
        decisions.append(CandidateDecision(span, reason))
    return HybridConstraintGraph(rules, batch.checkpoint_sha256, tuple(decisions))
