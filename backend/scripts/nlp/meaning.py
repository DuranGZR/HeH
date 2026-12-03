"""Offline semantic oracle; never a provider filter or an independent gold label."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

from heh_api.domain.search_intent import (
    PriceValue,
    QuantityValue,
    SearchCriterionNode,
    SearchExpression,
    SearchIntentV2,
)

MAX_MEANING_DEPTH = 8
MAX_MEANING_NODES = 256


class MeaningError(ValueError):
    """An expression or fixture cannot be evaluated without guessing."""


@dataclass(frozen=True)
class Atom:
    criterion: SearchCriterionNode
    role: Literal["product", "compatibility"] = "product"


@dataclass(frozen=True)
class Expression:
    operator: Literal["all_of", "any_of", "not"]
    children: tuple["Meaning", ...]


type Meaning = Atom | Expression
type SemanticKey = tuple[object, ...]


def _validate_tree(
    node: Meaning, depth: int = 1, count: int = 0, *, allow_preference: bool = True
) -> int:
    if depth > MAX_MEANING_DEPTH or count >= MAX_MEANING_NODES:
        raise MeaningError("Meaning exceeds depth/node limits")
    count += 1
    if isinstance(node, Expression):
        if node.operator not in {"all_of", "any_of", "not"}:
            raise MeaningError("Unknown expression operator")
        if node.operator == "not" and len(node.children) != 1:
            raise MeaningError("NOT requires exactly one child")
        for child in node.children:
            count = _validate_tree(
                child,
                depth + 1,
                count,
                allow_preference=allow_preference and node.operator == "all_of",
            )
    elif not isinstance(node, Atom):
        raise MeaningError("Unknown meaning node")
    elif not allow_preference and (
        not node.criterion.required or node.criterion.modality == "should"
    ):
        raise MeaningError("Soft preferences inside OR/NOT need an explicit policy")
    return count


def from_document(document: object) -> Meaning:
    """Read a bounded, human-authored recursive oracle document using existing value validators."""
    count = 0

    def read(value: object, depth: int) -> Meaning:
        nonlocal count
        count += 1
        if count > MAX_MEANING_NODES or depth > MAX_MEANING_DEPTH:
            raise MeaningError("Meaning exceeds depth/node limits")
        if not isinstance(value, dict) or len(value) != 1:
            raise MeaningError("Each meaning node needs exactly one operator")
        if "criterion" in value:
            criterion = value["criterion"]
            if not isinstance(criterion, dict) or "id" in criterion:
                raise MeaningError("Oracle criteria omit implementation IDs")
            return Atom(SearchCriterionNode.model_validate({**criterion, "id": "oracle"}))
        if "not" in value:
            return Expression("not", (read(value["not"], depth + 1),))
        for operator in ("all_of", "any_of"):
            if operator in value:
                children = value[operator]
                if not isinstance(children, list):
                    raise MeaningError("Boolean children must be a list")
                return Expression(
                    "all_of" if operator == "all_of" else "any_of",
                    tuple(read(child, depth + 1) for child in children),
                )
        raise MeaningError("Unknown meaning operator")

    return read(document, 1)


def from_intent(intent: SearchIntentV2) -> Meaning:
    """Interpret the current flat groups; NOT metadata must not invert not_in twice."""
    if any(r.kind in {"conditional", "fallback_to"} for r in intent.relations):
        raise MeaningError("Conditional/fallback scope requires an explicit user choice")
    targets = {r.target_id for r in intent.relations if r.kind == "compatible_with"}
    by_id = {
        criterion.id: Atom(criterion, "compatibility" if criterion.id in targets else "product")
        for criterion in intent.criteria
    }
    if intent.expression is not None:

        def read(expression: SearchExpression) -> Meaning:
            if expression.operator == "criterion":
                return by_id[expression.criterion_id or ""]
            return Expression(
                expression.operator, tuple(read(child) for child in expression.children)
            )

        return read(intent.expression)
    alternatives: list[Meaning] = []
    used: set[str] = set()
    seen: set[frozenset[str]] = set()
    for group in intent.logic_groups:
        if group.operator != "any_of":
            continue
        members = frozenset(group.criterion_ids)
        if members in seen:
            continue
        if members & used:
            raise MeaningError("Overlapping alternative groups need an explicit expression")
        seen.add(members)
        used.update(members)
        alternatives.append(Expression("any_of", tuple(by_id[key] for key in group.criterion_ids)))
    return Expression(
        "all_of",
        (*[atom for key, atom in by_id.items() if key not in used], *alternatives),
    )


def _decimal(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, str | int | Decimal):
        raise MeaningError("Fixture numbers must be decimal strings, integers or Decimal")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise MeaningError("Invalid fixture number") from exc
    if not number.is_finite() or number < 0:
        raise MeaningError("Fixture numbers must be finite and nonnegative")
    return number


def _number_key(value: Decimal | None) -> str | None:
    return None if value is None else format(value.normalize() if value else Decimal(0), "f")


def _atom_key(criterion: SearchCriterionNode) -> SemanticKey:
    value = criterion.value
    if isinstance(value, PriceValue):
        key: SemanticKey = (
            "price",
            value.currency,
            _number_key(value.min_amount or Decimal(0)),
            value.min_inclusive if value.min_amount is not None else True,
            _number_key(value.max_amount),
            value.max_inclusive if value.max_amount is not None else True,
        )
    elif isinstance(value, QuantityValue):
        key = (
            "quantity",
            value.feature,
            value.unit,
            criterion.operator,
            _number_key(value.amount),
            value.inclusive,
        )
    else:
        values = (value,) if isinstance(value, str) else tuple(sorted(set(value)))
        key = ("value", criterion.field, values, criterion.unit)
        if criterion.operator == "not_in":
            key = ("not", key)
    if not criterion.required or criterion.modality == "should":
        key = ("preference", criterion.modality, key)
    return key


def canonical_key(node: Meaning) -> SemanticKey:
    """Ignore IDs, source/confidence and commutative order, but preserve scope and bounds.

    This is structural normalization, not a proof of every Boolean equivalence.
    """
    _validate_tree(node)

    def key(current: Meaning) -> SemanticKey:
        if isinstance(current, Atom):
            atom = _atom_key(current.criterion)
            return ("compatible_with", atom) if current.role == "compatibility" else atom
        children = [key(child) for child in current.children]
        if current.operator == "not":
            child = children[0]
            if child[0] == "not" and isinstance(child[1], tuple):
                return child[1]
            return ("not", child)
        flattened: list[object] = []
        for child in children:
            if child[0] == current.operator:
                flattened.extend(child[1:])
            else:
                flattened.append(child)
        unique = sorted(set(flattened), key=repr)
        if len(unique) == 1 and isinstance(unique[0], tuple):
            return unique[0]
        return (current.operator, *unique)

    return key(node)


def intent_key(intent: SearchIntentV2) -> SemanticKey:
    by_id = {c.id: c for c in intent.criteria}
    return (
        intent.intent_type,
        intent.category_key,
        canonical_key(from_intent(intent)),
        tuple(
            sorted(
                (
                    (r.kind, _atom_key(by_id[r.source_id]), _atom_key(by_id[r.target_id]))
                    for r in intent.relations
                ),
                key=repr,
            )
        ),
    )


def _matches_atom(criterion: SearchCriterionNode, product: Mapping[str, object]) -> bool:
    if not criterion.required or criterion.modality == "should":
        return True
    value = criterion.value
    if criterion.field in {"unparsed", "sorting"}:
        raise MeaningError("Unparsed text and sorting have no hard-filter denotation")
    if isinstance(value, PriceValue):
        if "price" not in product:
            raise MeaningError("Fixture is missing price")
        price = _decimal(product["price"])
        low = value.min_amount
        high = value.max_amount
        return (low is None or price > low or (price == low and value.min_inclusive)) and (
            high is None or price < high or (price == high and value.max_inclusive)
        )
    if isinstance(value, QuantityValue):
        measured = product.get(value.feature)
        if not isinstance(measured, Mapping) or set(measured) != {"amount", "unit"}:
            raise MeaningError("Fixture needs a typed measurement for the requested feature")
        if measured["unit"] != value.unit:
            raise MeaningError("Mixed units need an explicit normalization policy")
        amount = _decimal(measured["amount"])
        if criterion.operator == "eq":
            return amount == value.amount
        if criterion.operator == "gte":
            return amount > value.amount or (amount == value.amount and value.inclusive)
        return amount < value.amount or (amount == value.amount and value.inclusive)
    if criterion.unit is not None:
        raise MeaningError("Scalar measurement metadata needs a typed denotation policy")
    if criterion.field not in product:
        raise MeaningError(f"Fixture is missing {criterion.field}")
    actual = product[criterion.field]
    actual_values = (actual,) if isinstance(actual, str) else actual
    if not isinstance(actual_values, list | tuple) or not all(
        isinstance(item, str) for item in actual_values
    ):
        raise MeaningError("Fixture categorical values must be strings or lists of strings")
    expected = (value,) if isinstance(value, str) else value
    overlap = bool(set(actual_values) & set(expected))
    return not overlap if criterion.operator == "not_in" else overlap


def matches(node: Meaning, product: Mapping[str, object]) -> bool:
    """Evaluate complete synthetic records; missing values are unknown, never implicit negatives."""
    _validate_tree(node)

    def evaluate(current: Meaning) -> bool:
        if isinstance(current, Atom):
            if current.role == "compatibility":
                if "compatible_models" not in product:
                    raise MeaningError("Fixture is missing compatible_models")
                return _matches_atom(current.criterion, {"model": product["compatible_models"]})
            return _matches_atom(current.criterion, product)
        # Evaluate every branch so missing fields cannot disappear through short-circuiting.
        results = [evaluate(child) for child in current.children]
        if current.operator == "not":
            return not results[0]
        return all(results) if current.operator == "all_of" else any(results)

    return evaluate(node)
