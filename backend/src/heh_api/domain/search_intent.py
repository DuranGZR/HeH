"""Pure domain models for Turkish CQU SearchIntent v2 AST and safe LinkResolution."""

import re
import unicodedata
from datetime import datetime
from decimal import Decimal
from typing import Final, Literal
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from heh_api.domain.taxonomy import (
    ONTOLOGY_SCHEMA_VERSION,
    IntentType,
    ModalityKind,
    PolarityKind,
)
from heh_api.domain.verification import (
    RouteStrategyKind,
    VerificationStatus,
    validate_provider_url,
)

MAX_QUERY_LENGTH: Final[int] = 500
MAX_CRITERIA_COUNT: Final[int] = 64
MAX_LOGIC_GROUPS: Final[int] = 32
MAX_GROUP_CRITERION_IDS: Final[int] = 32
MAX_CRITERION_VALUE_ITEMS: Final[int] = 32
PARSER_VERSION: Final[str] = "1.11.0"
MAX_PRICE_AMOUNT: Final[Decimal] = Decimal("1000000000")
CANONICAL_INTENT_SCHEMA_VERSION: Final[Literal["2.0.0"]] = "2.0.0"

LogicalOperator = Literal["all_of", "any_of", "not"]
CriterionField = Literal[
    "category",
    "brand",
    "color",
    "size",
    "gender",
    "price",
    "material",
    "attribute",
    "model",
    "sorting",
    "unparsed",
]
CriterionOperator = Literal["eq", "in", "not_in", "gte", "lte", "between"]
CriterionProvenance = Literal["rule", "ml_candidate", "user_edit"]
InputSourceKind = Literal["text", "voice"]
ConfidenceState = Literal["high", "review_required", "abstain"]
WarningLevel = Literal["none", "partial", "critical"]


_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_CONTROL_WHITESPACE_RE = re.compile(r"[\x00-\x1f\x7f]")
_CONVERSATIONAL_FILLER_PHRASES_RE = re.compile(
    r"(?<!\w)(?:bir\s+tane|bir\s+de|almak\s+istiyorum|bakmak\s+istiyorum|g[öo]rmek\s+istiyorum)(?!\w)"
)
_CONVERSATIONAL_FILLER_TOKENS_RE = re.compile(
    r"(?<!\w)(?:knk|ben|kendime|kendim|bana|bize|tane|adet|ayr[ıi]ca|bakmak|bak[ıi]yorum|bakaca[ğg][ıi]m|"
    r"almak|alsam|g[öo]rmek|istiyorum|ar[ıi]yorum|olsun|olan|marka(?:s[ıi])?|renk|rengi|"
    r"fiyat(?:[ıi])?|fiyar|aral[ıi][ğg][ıi]m|yenilemesi|b[üu]t[çc]e(?:m)?|l[üu]tfen|laz[ıi]m|gerek|[şs]art)(?!\w)"
)
_DANGLING_BIR_RE = re.compile(
    r"(?<!\w)bir(?!\w)(?!\s+(?:bin|y[üu]z|yuz|milyon|bu[çc]uk|bucuk|litre|l|kg|gr|g|gb|tb|"
    r"in[çc]|inc|saat|mah|cm|mm|w|hz|pa|db|mp)\b)"
)
_LEADING_EDGE_FILLER_RE = re.compile(r"^(?:[\s,;]+|(?:ve|ile|de|da|hem)\b)+")
_TRAILING_EDGE_FILLER_RE = re.compile(r"(?:[\s,;]+|\b(?:ve|ile|de|da|hem|i[çc]in|kadar))+$")


def strip_conversational_fillers(raw: str) -> str:
    """Strip harmless Turkish conversational filler without altering NOT or OR semantics."""
    cleaned = normalize_turkish_text(raw)
    cleaned = _CONVERSATIONAL_FILLER_PHRASES_RE.sub(" ", cleaned)
    cleaned = _CONVERSATIONAL_FILLER_TOKENS_RE.sub(" ", cleaned)
    cleaned = _DANGLING_BIR_RE.sub(" ", cleaned)
    cleaned = " ".join(cleaned.split())
    previous = None
    while cleaned and cleaned != previous:
        previous = cleaned
        cleaned = _LEADING_EDGE_FILLER_RE.sub("", cleaned).strip()
        cleaned = _TRAILING_EDGE_FILLER_RE.sub("", cleaned).strip()
    return cleaned


def normalize_display_query(raw: str) -> str:
    """Normalize Unicode NFC and strip invisible control characters cleanly."""
    nfc = unicodedata.normalize("NFC", raw)
    without_zero_width = _ZERO_WIDTH_RE.sub("", nfc)
    cleaned = _CONTROL_WHITESPACE_RE.sub(" ", without_zero_width)
    return " ".join(cleaned.strip().split())


def normalize_turkish_text(raw: str) -> str:
    """Lowercase text using Turkish locale rules (`İ -> i`, `I -> ı`) safely."""
    cleaned = normalize_display_query(raw)
    mapped = cleaned.replace("\u0130", "i").replace("I", "ı").lower()
    return mapped.replace("i\u0307", "i")


class PriceValue(BaseModel):
    """Typed monetary filter constraint in TRY (`prc=` candidate bounds)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    min_amount: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE_AMOUNT, decimal_places=2)
    max_amount: Decimal | None = Field(default=None, ge=0, le=MAX_PRICE_AMOUNT, decimal_places=2)
    min_inclusive: bool = True
    max_inclusive: bool = True
    currency: Literal["TRY"] = "TRY"

    @model_validator(mode="after")
    def _validate_bounds(self) -> "PriceValue":
        if self.min_amount is None and self.max_amount is None:
            raise ValueError("PriceValue requires at least one of min_amount or max_amount")
        if self.min_amount is not None and self.min_amount < Decimal("0"):
            raise ValueError("min_amount cannot be negative")
        if self.max_amount is not None and self.max_amount < Decimal("0"):
            raise ValueError("max_amount cannot be negative")
        if (
            self.min_amount is not None
            and self.max_amount is not None
            and self.min_amount > self.max_amount
        ):
            raise ValueError("min_amount cannot exceed max_amount")
        if self.min_amount == self.max_amount and not (self.min_inclusive and self.max_inclusive):
            raise ValueError("Exclusive equal bounds form an empty price interval")
        return self


class QuantityValue(BaseModel):
    """A technical measurement; comparison belongs to its criterion, never to TRY."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    amount: Decimal = Field(ge=0, le=MAX_PRICE_AMOUNT, decimal_places=6)
    unit: Literal[
        "gb",
        "tb",
        "mb",
        "kg",
        "g",
        "ml",
        "l",
        "cm",
        "mm",
        "inç",
        "pa",
        "db",
        "saat",
        "w",
        "hz",
        "mah",
        "mp",
    ]
    feature: str = Field(min_length=1, max_length=40, pattern=r"^[a-z_]+$")
    inclusive: bool = True


class SearchCriterionNode(BaseModel):
    """Single editable search criterion inside a SearchIntent v2 AST."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    field: CriterionField
    operator: CriterionOperator
    value: str | tuple[str, ...] | PriceValue | QuantityValue
    display_label: str = Field(min_length=1, max_length=120)
    required: bool = True
    polarity: PolarityKind = "positive"
    modality: ModalityKind = "must"
    explicit: bool = True
    provenance: CriterionProvenance = "rule"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source_span: str | None = Field(default=None, max_length=160)
    span_start: int | None = Field(default=None, ge=0)
    span_end: int | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=32)

    @model_validator(mode="before")
    @classmethod
    def _infer_negative_polarity_defaults(cls, raw_data: object) -> object:
        """Default omitted polarity/modality cleanly for `not_in` while catching contradictions."""
        if not isinstance(raw_data, dict):
            return raw_data
        if raw_data.get("operator") == "not_in":
            updated = dict(raw_data)
            if "polarity" not in updated or updated["polarity"] is None:
                updated["polarity"] = "negative"
            if "modality" not in updated or updated["modality"] is None:
                updated["modality"] = "must_not"
            return updated
        return raw_data

    @model_validator(mode="after")
    def _validate_field_value_types(self) -> "SearchCriterionNode":
        if self.field == "price":
            if not isinstance(self.value, PriceValue):
                raise ValueError("price criterion requires PriceValue")
            if self.operator not in {"lte", "gte", "between"}:
                raise ValueError("price criterion requires a price-bound operator")
            if self.operator == "lte" and (
                self.value.max_amount is None or self.value.min_amount not in {None, Decimal(0)}
            ):
                raise ValueError("lte requires an upper bound and no positive lower bound")
            if self.operator == "gte" and (
                self.value.min_amount is None or self.value.max_amount is not None
            ):
                raise ValueError("gte requires only a lower bound")
            if self.operator == "between" and (
                self.value.min_amount is None or self.value.max_amount is None
            ):
                raise ValueError("between requires both bounds")
        elif isinstance(self.value, QuantityValue):
            if self.field != "attribute" or self.operator not in {"gte", "lte", "eq"}:
                raise ValueError("QuantityValue requires an attribute comparison")
            if self.operator == "eq" and not self.value.inclusive:
                raise ValueError("An exact measurement must be inclusive")
        elif isinstance(self.value, PriceValue):
            raise ValueError("PriceValue is only valid for field='price'")
        elif self.operator not in {"eq", "in", "not_in"}:
            raise ValueError("Non-price criteria require eq, in or not_in")
        elif (self.operator == "eq") != isinstance(self.value, str):
            raise ValueError("eq requires a string; in/not_in require a value tuple")
        values = (self.value,) if isinstance(self.value, str) else self.value
        if isinstance(values, tuple) and (
            not values
            or any(not value.strip() or len(value) > MAX_QUERY_LENGTH for value in values)
        ):
            raise ValueError("criterion values must be nonempty strings of at most 500 characters")
        if isinstance(self.value, tuple) and len(self.value) > MAX_CRITERION_VALUE_ITEMS:
            raise ValueError(f"criterion tuple cannot exceed {MAX_CRITERION_VALUE_ITEMS} items")

        if self.operator == "not_in":
            if self.polarity != "negative" or self.modality != "must_not":
                raise ValueError(
                    "not_in criteria must have polarity='negative' and modality='must_not'"
                )
        elif self.polarity == "negative" or self.modality == "must_not":
            raise ValueError("Only not_in criteria may use negative polarity or must_not modality")

        if (self.span_start is None) != (self.span_end is None):
            raise ValueError("span_start and span_end must both be set or both None")
        if (
            self.span_start is not None
            and self.span_end is not None
            and self.span_end <= self.span_start
        ):
            raise ValueError("span_end must be strictly greater than span_start")
        return self


class ConstraintGroup(BaseModel):
    """Boolean AST node grouping criterion IDs (`all_of`, `any_of`, `not`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    operator: LogicalOperator
    criterion_ids: tuple[str, ...] = Field(min_length=1, max_length=MAX_GROUP_CRITERION_IDS)


class CriterionReplacement(BaseModel):
    """Non-executable trace of one explicit correction; previous is never an active predicate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    relation: Literal["replaces"] = "replaces"
    previous: SearchCriterionNode
    replacement_id: str = Field(min_length=1, max_length=64)
    marker: Literal["pardon", "demek istedim"]
    marker_start: int = Field(ge=0)
    marker_end: int = Field(gt=0)


class CriterionRelation(BaseModel):
    """Explicit relation between editable predicates; never a provider filter ID."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["conditional", "fallback_to", "model_of", "compatible_with", "attribute_of"]
    source_id: str = Field(min_length=1, max_length=64)
    target_id: str = Field(min_length=1, max_length=64)


class SearchExpression(BaseModel):
    """Bounded Boolean tree; criterion values remain in the editable criterion registry."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    operator: Literal["criterion", "all_of", "any_of", "not"]
    criterion_id: str | None = Field(default=None, min_length=1, max_length=64)
    children: tuple["SearchExpression", ...] = Field(default=(), max_length=32)

    @model_validator(mode="before")
    @classmethod
    def _bound_tree(cls, value: object) -> object:
        pending = [(value, 1)]
        count = 0
        while pending:
            current, depth = pending.pop()
            count += 1
            if depth > 8 or count > 128:
                raise ValueError("Expression exceeds depth/node limits")
            children = (
                current.get("children", ())
                if isinstance(current, dict)
                else current.children
                if isinstance(current, cls)
                else ()
            )
            if isinstance(children, list | tuple):
                pending.extend((child, depth + 1) for child in children)
        return value

    @model_validator(mode="after")
    def _validate_shape(self) -> "SearchExpression":
        if self.operator == "criterion":
            if self.criterion_id is None or self.children:
                raise ValueError("Criterion expressions require one ID and no children")
        elif self.criterion_id is not None or not self.children:
            raise ValueError("Boolean expressions require children and no criterion ID")
        elif self.operator == "not" and len(self.children) != 1:
            raise ValueError("NOT requires exactly one child")
        return self


class SearchIntentV2(BaseModel):
    """Canonical editable SearchIntent v2 AST (provider-independent)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["2.0.0", "2.1.0", "2.2.0"] = CANONICAL_INTENT_SCHEMA_VERSION
    ontology_version: str = Field(default=ONTOLOGY_SCHEMA_VERSION, min_length=1, max_length=32)
    span_coordinate_space: Literal["normalized_query"] = "normalized_query"
    intent_type: IntentType = "product_search"
    raw_query: str = Field(min_length=1, max_length=MAX_QUERY_LENGTH)
    normalized_query: str = Field(min_length=1, max_length=MAX_QUERY_LENGTH)
    locale: Literal["tr-TR"] = "tr-TR"
    input_source: InputSourceKind = "text"
    category_key: str | None = Field(default=None, max_length=64)
    criteria: tuple[SearchCriterionNode, ...] = Field(default=(), max_length=MAX_CRITERIA_COUNT)
    logic_groups: tuple[ConstraintGroup, ...] = Field(default=(), max_length=MAX_LOGIC_GROUPS)
    expression: SearchExpression | None = None
    replacements: tuple[CriterionReplacement, ...] = Field(default=(), max_length=1)
    relations: tuple[CriterionRelation, ...] = Field(default=(), max_length=32)

    @field_validator("raw_query", "normalized_query", mode="before")
    @classmethod
    def _strip_and_validate_non_blank_query(cls, raw_value: object) -> str:
        if not isinstance(raw_value, str):
            raise ValueError("query must be a string")
        cleaned = normalize_display_query(raw_value)
        if not cleaned:
            raise ValueError("query must not be empty or whitespace")
        if len(cleaned) > MAX_QUERY_LENGTH:
            raise ValueError(f"query cannot exceed {MAX_QUERY_LENGTH} characters")
        return cleaned

    @model_validator(mode="after")
    def _validate_ast_integrity(self) -> "SearchIntentV2":
        # Parser spans always refer to normalized_query, including length-changing ASR aliases.
        max_span_bound = len(self.normalized_query)
        nodes_by_id: dict[str, SearchCriterionNode] = {}
        for criterion in self.criteria:
            if criterion.id in nodes_by_id:
                raise ValueError(f"Duplicate criterion id in SearchIntentV2: {criterion.id}")
            if criterion.span_end is not None and criterion.span_end > max_span_bound:
                raise ValueError(
                    f"Criterion '{criterion.id}' span_end ({criterion.span_end}) "
                    "exceeds query length"
                )
            nodes_by_id[criterion.id] = criterion

        for group in self.logic_groups:
            seen_group_ids: set[str] = set()
            for criterion_id in group.criterion_ids:
                if criterion_id in seen_group_ids:
                    raise ValueError(
                        f"ConstraintGroup contains duplicate criterion id: {criterion_id}"
                    )
                seen_group_ids.add(criterion_id)
                node = nodes_by_id.get(criterion_id)
                if node is None:
                    raise ValueError(
                        f"ConstraintGroup references unknown criterion id: {criterion_id}"
                    )
                if group.operator == "not" and (
                    node.operator != "not_in" or node.polarity != "negative"
                ):
                    raise ValueError(
                        f"NOT group cannot reference positive criterion '{criterion_id}'"
                    )
                if group.operator in {"all_of", "any_of"} and (
                    node.operator == "not_in" or node.polarity == "negative"
                ):
                    raise ValueError(
                        f"{group.operator} group cannot reference negative "
                        f"criterion '{criterion_id}'"
                    )
        if self.expression is not None:
            if self.schema_version not in {"2.1.0", "2.2.0"} or self.logic_groups:
                raise ValueError(
                    "Expression requires schema 2.1.0/2.2.0 and no legacy logic groups"
                )
            referenced: set[str] = set()
            pending = [(self.expression, True)]
            while pending:
                expression, allow_preference = pending.pop()
                if expression.operator == "criterion":
                    node = nodes_by_id.get(expression.criterion_id or "")
                    if node is None:
                        raise ValueError("Expression references an unknown criterion")
                    if not allow_preference and (not node.required or node.modality == "should"):
                        raise ValueError("Soft preferences inside OR/NOT need an explicit policy")
                    referenced.add(node.id)
                else:
                    pending.extend(
                        (child, allow_preference and expression.operator == "all_of")
                        for child in expression.children
                    )
            if referenced != set(nodes_by_id):
                raise ValueError("Expression must account for every criterion")
        elif self.schema_version in {"2.1.0", "2.2.0"}:
            raise ValueError("Expression schemas require an expression")
        if self.relations and self.schema_version != "2.2.0":
            raise ValueError("Relations require schema 2.2.0")
        for relation in self.relations:
            source = nodes_by_id.get(relation.source_id)
            target = nodes_by_id.get(relation.target_id)
            if source is None or target is None or source.id == target.id:
                raise ValueError("Relation requires two existing predicates")
            if source.operator == "not_in" or target.operator == "not_in":
                raise ValueError("Relation endpoints must be positive predicates")
            valid = (
                (
                    relation.kind == "conditional"
                    and source.field == "brand"
                    and target.field == "color"
                )
                or (relation.kind == "fallback_to" and source.field == target.field == "brand")
                or (
                    relation.kind == "model_of"
                    and source.field == "model"
                    and target.field == "brand"
                )
                or (
                    relation.kind == "compatible_with"
                    and source.field == "category"
                    and target.field == "model"
                )
                or (
                    relation.kind == "attribute_of"
                    and source.field == "attribute"
                    and target.field in {"category", "model"}
                )
            )
            if not valid:
                raise ValueError("Relation endpoint roles do not match")
            if relation.kind == "compatible_with" and source.value not in {
                "telefon_kilifi",
                "laptop_kilifi",
                "saat_kordonu",
            }:
                raise ValueError("Compatibility requires an accessory product target")
            if relation.kind in {"conditional", "fallback_to"} and self.intent_type != "ambiguous":
                raise ValueError("Conditional/fallback scope requires explicit clarification")
        for event in self.replacements:
            previous = event.previous
            target = nodes_by_id.get(event.replacement_id)
            if (
                target is None
                or previous.id in nodes_by_id
                or previous.field != target.field
                or previous.operator != target.operator
                or previous.required != target.required
                or previous.modality != target.modality
            ):
                raise ValueError(
                    "Replacement requires a retracted predicate and a compatible active target"
                )
            if isinstance(previous.value, QuantityValue) and (
                not isinstance(target.value, QuantityValue)
                or previous.value.feature != target.value.feature
            ):
                raise ValueError("Replacement cannot change measurement role")
            if (
                previous.span_start is None
                or previous.span_end is None
                or previous.source_span is None
                or self.normalized_query[previous.span_start : previous.span_end]
                != previous.source_span
                or previous.span_end > event.marker_start
                or event.marker_end > len(self.normalized_query)
                or self.normalized_query[event.marker_start : event.marker_end] != event.marker
            ):
                raise ValueError("Replacement trace must match the original normalized query spans")
        return self


class LinkFilterItem(BaseModel):
    """Transparent classification outcome for a single search criterion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    criterion_id: str = Field(min_length=1, max_length=64)
    field: CriterionField
    label: str = Field(min_length=1, max_length=160)
    operator: CriterionOperator
    status: VerificationStatus
    url_param: str | None = Field(default=None, max_length=64)
    url_value: str | None = Field(default=None, max_length=256)
    reason: str = Field(min_length=1, max_length=240)
    evidence_ref: str | None = Field(default=None, max_length=160)


class ClarificationOption(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^branch-[0-3]$")
    label: str = Field(min_length=1, max_length=160)


class SearchGuidance(BaseModel):
    """Actionable query understanding, separate from provider filter availability."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    state: Literal["ready", "partial", "clarify"]
    code: Literal[
        "complete", "partial_support", "category_choice", "ambiguous_conditions", "unknown_product"
    ]
    summary: str = Field(min_length=1, max_length=320)
    question: str | None = Field(default=None, max_length=240)
    criterion_ids: tuple[str, ...] = Field(default=(), max_length=MAX_CRITERIA_COUNT)
    options: tuple[ClarificationOption, ...] = Field(default=(), max_length=4)

    @model_validator(mode="after")
    def validate_question(self) -> "SearchGuidance":
        if self.options and self.state != "clarify":
            raise ValueError("Choices require clarification")
        if (self.state == "clarify" and not (self.question and self.question.strip())) or (
            self.state != "clarify" and self.question is not None
        ):
            raise ValueError("Clarify requires a question; other guidance states must omit it")
        return self


class LinkResolution(BaseModel):
    """Allowlisted Trendyol search link paired with per-criterion verification honesty."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: Literal["trendyol"] = "trendyol"
    url: str = Field(min_length=1, max_length=2048)
    route_strategy: RouteStrategyKind
    mapping_version: str = Field(min_length=1, max_length=64)
    applied_filters: tuple[LinkFilterItem, ...] = ()
    query_only: tuple[LinkFilterItem, ...] = ()
    unsupported: tuple[LinkFilterItem, ...] = ()
    warning_level: WarningLevel = "none"
    verification_notice: str = Field(min_length=1, max_length=320)
    verified_at: datetime | None = None
    guidance: SearchGuidance | None = None
    search_text: str | None = Field(default=None, max_length=2048)

    @model_validator(mode="after")
    def _validate_resolution_safety(self) -> "LinkResolution":
        validate_provider_url(self.url, self.route_strategy, enforce_allowlisted_params=True)
        if self.search_text is not None:
            actual = parse_qs(urlparse(self.url).query).get("q", [])
            if actual != [self.search_text]:
                raise ValueError("search_text must match the URL q parameter")

        for item in self.applied_filters:
            if item.operator == "not_in":
                raise ValueError("Negative not_in criteria cannot be placed in applied_filters")
            if item.status not in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}:
                raise ValueError(
                    f"applied_filters requires verified status, received '{item.status}'"
                )
            if not item.url_param or not item.evidence_ref:
                raise ValueError("applied_filters items require url_param and evidence_ref")

        for item in self.unsupported:
            if item.status != "UNSUPPORTED":
                raise ValueError(
                    f"unsupported items must have UNSUPPORTED status, got '{item.status}'"
                )

        return self
