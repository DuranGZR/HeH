import type { SearchIntentV2Output } from "../src/api";
import {
  removeCriterionFromIntent,
  removeOptionFromOrIntent,
  updatePriceCriterionInIntent,
} from "../src/features/search/criteriaAst";
import { toInputIntent } from "../src/features/search/demoFixtures";

it("preserves numeric bounds and NOT through brand, price and criterion edits", () => {
  const quantity = {
    id: "unit-1",
    field: "attribute",
    operator: "gte",
    value: { amount: "120", unit: "hz", feature: "refresh_rate", inclusive: true },
    display_label: "Yenileme hızı: ≥ 120 hz",
  } as const;
  const exclusion = {
    id: "color-not-1",
    field: "color",
    operator: "not_in",
    value: ["beyaz"],
    display_label: "Beyaz olmasın",
    polarity: "negative",
    modality: "must_not",
  } as const;
  const initial: SearchIntentV2Output = {
    raw_query: "Samsung veya Dell monitör 5000-10000 TL en az 120 Hz beyaz olmasın",
    normalized_query: "samsung veya dell monitör 5000-10000 tl en az 120 hz beyaz olmasın",
    intent_type: "product_search",
    criteria: [
      {
        id: "cat-1",
        field: "category",
        operator: "eq",
        value: "monitor",
        display_label: "Monitör",
      },
      {
        id: "brand-or-1",
        field: "brand",
        operator: "in",
        value: ["samsung", "dell"],
        display_label: "Samsung veya Dell",
      },
      {
        id: "price-1",
        field: "price",
        operator: "between",
        value: { min_amount: "5000", max_amount: "10000" },
        display_label: "5000-10000 TL",
      },
      quantity,
      exclusion,
    ],
    logic_groups: [
      { operator: "all_of", criterion_ids: ["cat-1", "brand-or-1", "price-1", "unit-1"] },
      { operator: "any_of", criterion_ids: ["brand-or-1"] },
      { operator: "not", criterion_ids: ["color-not-1"] },
    ],
  };
  const brandEdited = removeOptionFromOrIntent(initial, "brand-or-1", "samsung");
  const priceEdited = updatePriceCriterionInIntent(brandEdited, "price-1", "6000", "9000");
  expect(priceEdited).not.toBeNull();
  if (priceEdited === null) throw new Error("Expected a valid price edit");
  const payload = toInputIntent(removeCriterionFromIntent(priceEdited, "cat-1"));
  expect(payload.criteria).toEqual(expect.arrayContaining([quantity, exclusion]));
  expect(payload.criteria?.find((c) => c.id === "brand-or-1")?.value).toBe("dell");
  expect(payload.criteria?.find((c) => c.id === "price-1")?.value).toEqual(
    expect.objectContaining({ min_amount: "6000", max_amount: "9000" }),
  );
  expect(payload.logic_groups).toContainEqual({ operator: "not", criterion_ids: ["color-not-1"] });
});
