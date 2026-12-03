"""Bounded scope projection and explicit branch selection; no NLP or provider IDs."""

from heh_api.domain.search_intent import (
    ClarificationOption,
    CriterionRelation,
    QuantityValue,
    SearchExpression,
    SearchIntentV2,
)


def conjunction_ids(node: SearchExpression) -> tuple[str, ...] | None:
    if node.operator == "criterion":
        return (node.criterion_id or "",)
    if node.operator != "all_of":
        return None
    ids: list[str] = []
    for child in node.children:
        current = conjunction_ids(child)
        if current is None:
            return None
        ids.extend(current)
    return tuple(ids)


def _branches(intent: SearchIntentV2) -> tuple[tuple[str, ...], tuple[tuple[str, ...], ...]] | None:
    root = intent.expression
    if root is None:
        return None
    common: list[str] = []
    alternatives: SearchExpression | None = root if root.operator == "any_of" else None
    if root.operator == "all_of":
        for child in root.children:
            if child.operator == "any_of" and alternatives is None:
                alternatives = child
            else:
                ids = conjunction_ids(child)
                if ids is None:
                    return None
                common.extend(ids)
    if alternatives is None or not 2 <= len(alternatives.children) <= 4:
        return None
    branches = tuple(conjunction_ids(child) for child in alternatives.children)
    if any(branch is None for branch in branches):
        return None
    return tuple(common), tuple(branch for branch in branches if branch is not None)


def clarification_options(intent: SearchIntentV2) -> tuple[ClarificationOption, ...]:
    branches = _branches(intent)
    if branches is None:
        return ()
    by_id = {c.id: c for c in intent.criteria}
    return tuple(
        ClarificationOption(
            id=f"branch-{index}", label=" · ".join(by_id[key].display_label for key in branch)[:160]
        )
        for index, branch in enumerate(branches[1])
    )


def select_branch(intent: SearchIntentV2, choice_id: str) -> SearchIntentV2:
    branches = _branches(intent)
    options = clarification_options(intent)
    selected = next((index for index, option in enumerate(options) if option.id == choice_id), None)
    if branches is None or selected is None:
        raise ValueError("Choice is not available for this intent")
    active = set((*branches[0], *branches[1][selected]))
    relations = tuple(
        r
        for r in intent.relations
        if r.kind not in {"conditional", "fallback_to"}
        and r.source_id in active
        and r.target_id in active
    )
    criteria = tuple(
        c.model_copy(update={"provenance": "user_edit"}) for c in intent.criteria if c.id in active
    )
    data = intent.model_dump()
    data.update(
        criteria=criteria,
        intent_type="product_search",
        relations=relations,
        logic_groups=(),
        schema_version="2.2.0" if relations else "2.0.0",
        expression=SearchExpression(
            operator="all_of",
            children=tuple(
                SearchExpression(operator="criterion", criterion_id=c.id) for c in criteria
            ),
        )
        if relations
        else None,
        replacements=tuple(
            event for event in intent.replacements if event.replacement_id in active
        ),
        category_key=intent.category_key if any(c.field == "category" for c in criteria) else None,
    )
    return SearchIntentV2.model_validate(data)


def enrich_relations(intent: SearchIntentV2) -> SearchIntentV2:
    """Annotate only explicit, unambiguous known product roles; never invent an entity."""
    if intent.intent_type != "product_search" or intent.expression is not None:
        return intent
    models = [
        c
        for c in intent.criteria
        if c.field == "model" and c.operator == "eq" and isinstance(c.value, str)
    ]
    brands = [c for c in intent.criteria if c.field == "brand" and c.operator == "eq"]
    categories = [c for c in intent.criteria if c.field == "category" and c.operator == "eq"]
    relations: list[CriterionRelation] = []
    families = {
        "iphone": "apple",
        "macbook": "apple",
        "matebook": "huawei",
        "air max": "nike",
        "galaxy": "samsung",
    }
    if len(models) == len(brands) == 1:
        model, brand = models[0], brands[0]
        if any(
            isinstance(model.value, str)
            and (model.value == prefix or model.value.startswith(prefix + " "))
            and brand.value == expected
            for prefix, expected in families.items()
        ):
            relations.append(
                CriterionRelation(kind="model_of", source_id=model.id, target_id=brand.id)
            )
    if len(categories) == 1:
        relations.extend(
            CriterionRelation(kind="attribute_of", source_id=c.id, target_id=categories[0].id)
            for c in intent.criteria
            if isinstance(c.value, QuantityValue) and c.operator != "not_in"
        )
    if not relations or len(relations) > 32:
        return intent
    by_id = {
        c.id: SearchExpression(operator="criterion", criterion_id=c.id) for c in intent.criteria
    }
    used: set[str] = set()
    children: list[SearchExpression] = []
    for group in intent.logic_groups:
        if group.operator == "any_of":
            if used.intersection(group.criterion_ids):
                return intent
            used.update(group.criterion_ids)
            group_children = tuple(by_id[key] for key in group.criterion_ids)
            children.append(
                group_children[0]
                if len(group_children) == 1
                else SearchExpression(operator="any_of", children=group_children)
            )
    children.extend(node for key, node in by_id.items() if key not in used)
    data = intent.model_dump()
    data.update(
        schema_version="2.2.0",
        relations=tuple(relations),
        expression=SearchExpression(operator="all_of", children=tuple(children)),
        logic_groups=(),
    )
    return SearchIntentV2.model_validate(data)
