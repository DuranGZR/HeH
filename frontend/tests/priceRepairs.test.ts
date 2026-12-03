import type { SearchIntentV2Output } from "../src/api";
import {
  removeCriterionFromIntent,
  updatePriceCriterionInIntent,
} from "../src/features/search/criteriaAst";
import { toInputIntent } from "../src/features/search/demoFixtures";
import { isHistoryIntent } from "../src/services/storage/historySnapshot";

function fixture(): SearchIntentV2Output {
  const query = "en fazla 10000 tl, pardon 12000 tl laptop";
  return {
    schema_version: "2.0.0",
    raw_query: query,
    normalized_query: query,
    criteria: [
      { id: "cat", field: "category", operator: "eq", value: "laptop", display_label: "Laptop" },
      {
        id: "price-1",
        field: "price",
        operator: "lte",
        value: { max_amount: "12000" },
        display_label: "12000 TL",
      },
    ],
    replacements: [
      {
        relation: "replaces",
        replacement_id: "price-1",
        marker: "pardon",
        marker_start: query.indexOf("pardon"),
        marker_end: query.indexOf("pardon") + 6,
        previous: {
          id: "price-retracted-1",
          field: "price",
          operator: "lte",
          value: { max_amount: "10000" },
          display_label: "10000 TL",
          source_span: "en fazla 10000 tl",
          span_start: 0,
          span_end: 17,
        },
      },
    ],
  };
}

it("keeps trace through JSON history export and replay input without activating the old budget", () => {
  const restored: unknown = JSON.parse(JSON.stringify(fixture()));
  expect(isHistoryIntent(restored)).toBe(true);
  if (!isHistoryIntent(restored)) throw new Error("Invalid fixture");
  const input = toInputIntent(restored);
  expect(input.replacements).toEqual(fixture().replacements);
  expect(input.criteria?.filter((c) => c.field === "price").map((c) => c.value)).toEqual([
    { max_amount: "12000" },
  ]);
});

it("prunes a removed or edited target while retaining the original undo snapshot", () => {
  const original = fixture();
  const before = JSON.stringify(original);
  const removed = removeCriterionFromIntent(original, "price-1");
  expect(removed.replacements).toEqual([]);
  expect(isHistoryIntent(removed)).toBe(true);
  expect(removeCriterionFromIntent(original, "cat").replacements).toEqual(original.replacements);
  const edited = updatePriceCriterionInIntent(original, "price-1", null, "13000");
  expect(edited?.replacements).toEqual([]);
  expect(isHistoryIntent(edited)).toBe(true);
  expect(JSON.stringify(original)).toBe(before);
  expect(updatePriceCriterionInIntent(original, "price-1", null, "12000")).toBe(original);
});

it.each([
  { replacement_id: "missing" },
  { replacement_id: "cat" },
  { marker_start: -1 },
  { marker_end: 999 },
  { marker: "unknown" },
  { relation: "unknown" },
])("rejects damaged replacement metadata: %j", (patch) => {
  const intent = fixture();
  const event = intent.replacements?.[0];
  if (!event) throw new Error("Missing trace fixture");
  expect(isHistoryIntent({ ...intent, replacements: [{ ...event, ...patch }] })).toBe(false);
});

it.each([
  { id: "price-1" },
  { span_end: 999 },
  { source_span: "wrong" },
  { value: "10000" },
  { modality: "should" },
])("rejects an invalid retracted price: %j", (patch) => {
  const intent = fixture();
  const event = intent.replacements?.[0];
  if (!event) throw new Error("Missing trace fixture");
  expect(
    isHistoryIntent({
      ...intent,
      replacements: [{ ...event, previous: { ...event.previous, ...patch } }],
    }),
  ).toBe(false);
});
