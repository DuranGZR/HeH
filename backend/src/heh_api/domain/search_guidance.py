"""Build a deterministic explanation and one clarification question from actual intent."""

from heh_api.domain.search_intent import (
    LinkFilterItem,
    QuantityValue,
    SearchGuidance,
    SearchIntentV2,
)


def build_search_guidance(
    intent: SearchIntentV2,
    applied: list[LinkFilterItem],
    text: list[LinkFilterItem],
    unsupported: list[LinkFilterItem],
) -> SearchGuidance:
    summary = (
        f"{len(applied)} ölçüt doğrulanan filtrelere, {len(text)} ölçüt arama metnine aktarıldı. "
        f"{len(unsupported)} koşul uygulanamadı."
    )
    categories = list(
        dict.fromkeys(
            c.display_label
            for c in intent.criteria
            if c.field == "category" and c.operator != "not_in"
        )
    )
    if intent.intent_type == "ambiguous":
        if len(categories) > 1:
            return SearchGuidance(
                state="clarify",
                code="category_choice",
                summary=summary,
                question=f"Hangi tek ürün türünü arıyorsun: {' veya '.join(categories[:3])[:150]}?",
                criterion_ids=tuple(c.id for c in intent.criteria if c.field == "category"),
            )
        unresolved = [c for c in intent.criteria if c.field == "unparsed"]
        question = (
            f"Şu koşulu netleştirir misin: «{unresolved[0].display_label[:120]}»?"
            if unresolved
            else "Birbiriyle çelişen koşulları düzenler misin?"
        )
        return SearchGuidance(
            state="clarify",
            code="ambiguous_conditions",
            summary=summary,
            question=question,
            criterion_ids=tuple(c.id for c in unresolved or intent.criteria),
        )
    if (
        intent.intent_type == "unsupported"
        or not (applied or text)
        or not any(
            c.field != "price" and not isinstance(c.value, QuantityValue) and c.operator != "not_in"
            for c in intent.criteria
        )
    ):
        return SearchGuidance(
            state="clarify",
            code="unknown_product",
            summary=summary,
            question="Hangi ürünü arıyorsun? Ürün türünü de belirterek aramanı düzenle.",
            criterion_ids=tuple(c.id for c in intent.criteria),
        )
    partial = bool(text or unsupported)
    return SearchGuidance(
        state="partial" if partial else "ready",
        code="partial_support" if partial else "complete",
        summary=summary,
        criterion_ids=tuple(item.criterion_id for item in (*text, *unsupported)),
    )
