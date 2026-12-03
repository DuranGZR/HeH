"""D48 review policy. Calibrated mention reliability never grants filter authority."""

import math
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateField,
    HybridConstraintGraph,
)

SCORE_DEFINITION = "minimum_argmax_first_wordpiece"


class ConfidencePolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: Literal["1.0.0"]
    checkpoint_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    coordinate_space: Literal["normalized_query"]
    score_definition: Literal["minimum_argmax_first_wordpiece"]
    coefficient: float = Field(ge=0, allow_inf_nan=False)
    intercept: float = Field(allow_inf_nan=False)
    calibration_enabled: bool
    thresholds: dict[CandidateField, float | None]
    automatic_constraints: Literal[False] = False
    display_confidence_percent: Literal[False] = False
    semantic_enabled: Literal[False] = False

    @model_validator(mode="after")
    def validate_thresholds(self) -> "ConfidencePolicy":
        fields = {"category", "brand", "color", "size", "gender", "material", "attribute", "model"}
        if set(self.thresholds) != fields:
            raise ValueError("Every slot needs an explicit threshold or abstention")
        if any(
            t is not None and (not math.isfinite(t) or not 0 <= t <= 1)
            for t in self.thresholds.values()
        ):
            raise ValueError("Thresholds must be finite probabilities")
        return self


def calibrated_probability(raw: float, coefficient: float, intercept: float) -> float:
    if not all(math.isfinite(x) for x in (raw, coefficient, intercept)) or not 0 <= raw <= 1:
        raise ValueError("Nonfinite or invalid calibration input")
    clipped = min(max(raw, 1e-6), 1 - 1e-6)
    value = coefficient * math.log(clipped / (1 - clipped)) + intercept
    return 1 / (1 + math.exp(-max(-700, min(value, 700))))


@dataclass(frozen=True)
class ReviewDecision:
    field: CandidateField
    start: int
    end: int
    action: Literal["review_required", "manual_review", "abstain"]
    reason: str


def apply_confidence_policy(
    graph: HybridConstraintGraph, policy: ConfidencePolicy
) -> tuple[ReviewDecision, ...]:
    """Return review states only, with no probability/percentage in the outward decision."""
    unsafe_context = (
        graph.rules.has_conflict
        or graph.rules.has_ambiguity
        or graph.rules.is_ood
        or graph.rules.confidence_state == "abstain"
        or graph.rules.intent.expression is not None
        or bool(graph.rules.intent.replacements)
        or any(g.operator != "all_of" for g in graph.rules.intent.logic_groups)
    )
    result = []
    for decision in graph.decisions:
        span = decision.candidate
        action: Literal["review_required", "manual_review", "abstain"] = "manual_review"
        reason: str = decision.reason
        if decision.reason == "covered_by_rule":
            action = "abstain"
        elif graph.checkpoint_sha256 != policy.checkpoint_sha256:
            reason = "calibration_checkpoint_mismatch"
        elif decision.reason != "review_required":
            pass
        elif unsafe_context:
            reason = "unsafe_rule_scope"
        elif not policy.calibration_enabled or policy.thresholds[span.field] is None:
            reason = "insufficient_calibration_support"
        else:
            probability = calibrated_probability(
                span.raw_score, policy.coefficient, policy.intercept
            )
            threshold = policy.thresholds[span.field]
            if threshold is not None and probability >= threshold:
                action = "review_required"
                reason = "validated_review_threshold"
            else:
                action = "abstain"
                reason = "below_review_threshold"
        result.append(ReviewDecision(span.field, span.start, span.end, action, reason))
    return tuple(result)
