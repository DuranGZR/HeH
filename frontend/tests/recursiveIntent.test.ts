import type { SearchExpressionOutput, SearchIntentV2Output } from "../src/api";
import {
  removeCriterionFromIntent,
  updatePriceCriterionInIntent,
  buildCriteriaGroupViewModels,
} from "../src/features/search/criteriaAst";
import { toInputIntent } from "../src/features/search/demoFixtures";
import { isHistoryIntent } from "../src/services/storage/historySnapshot";
import { WebLocalRepository } from "../src/services/storage/webStorageRepository";

const ref = (id: string): SearchExpressionOutput => ({ operator: "criterion", criterion_id: id });

function fixture(): SearchIntentV2Output {
  return {
    schema_version: "2.1.0",
    raw_query: "Samsung siyah veya Dell beyaz monitör",
    normalized_query: "samsung siyah veya dell beyaz monitör",
    criteria: [
      { id: "samsung", field: "brand", operator: "eq", value: "samsung", display_label: "Samsung" },
      { id: "black", field: "color", operator: "eq", value: "siyah", display_label: "Siyah" },
      { id: "dell", field: "brand", operator: "eq", value: "dell", display_label: "Dell" },
      { id: "white", field: "color", operator: "eq", value: "beyaz", display_label: "Beyaz" },
    ],
    expression: {
      operator: "any_of",
      children: [
        { operator: "all_of", children: [ref("samsung"), ref("black")] },
        { operator: "all_of", children: [ref("dell"), ref("white")] },
      ],
    },
  };
}

it("prunes only the edited predicate while preserving the other branch and undo snapshot", () => {
  const original = fixture();
  const snapshot = JSON.stringify(original);
  const edited = removeCriterionFromIntent(original, "black");
  expect(edited.expression).toEqual({
    operator: "any_of",
    children: [ref("samsung"), { operator: "all_of", children: [ref("dell"), ref("white")] }],
  });
  expect(isHistoryIntent(edited)).toBe(true);
  expect(toInputIntent(edited).expression).toEqual(edited.expression);
  expect(JSON.stringify(original)).toBe(snapshot);
  expect(toInputIntent(original).expression).toEqual(fixture().expression);
});

it("removes empty branches and a final NOT without creating a dangling reference", () => {
  let edited = fixture();
  for (const id of ["samsung", "black"]) edited = removeCriterionFromIntent(edited, id);
  expect(edited.expression).toEqual({ operator: "all_of", children: [ref("dell"), ref("white")] });
  for (const id of ["dell", "white"]) edited = removeCriterionFromIntent(edited, id);
  expect(edited.schema_version).toBe("2.0.0");
  expect(edited.expression).toBeNull();
  expect(edited.criteria).toEqual([]);
  const negative = {
    ...fixture(),
    criteria: fixture().criteria?.slice(0, 1),
    expression: { operator: "not" as const, children: [ref("samsung")] },
  };
  expect(removeCriterionFromIntent(negative, "samsung").expression).toBeNull();
});

it("keeps the expression when editing an attached price and never renders it as flat AND chips", () => {
  const original = fixture();
  if (!original.expression) throw new Error("Fixture requires scope");
  const intent: SearchIntentV2Output = {
    ...original,
    criteria: [
      ...(original.criteria ?? []),
      {
        id: "price",
        field: "price",
        operator: "lte",
        value: { max_amount: "10000" },
        display_label: "10000 TL",
      },
    ],
    expression: { operator: "all_of", children: [original.expression, ref("price")] },
  };
  const edited = updatePriceCriterionInIntent(intent, "price", null, "12000");
  expect(edited?.expression).toEqual(intent.expression);
  expect(isHistoryIntent(edited)).toBe(true);
  expect(
    buildCriteriaGroupViewModels(
      [
        {
          criterionId: "samsung",
          field: "brand",
          label: "Samsung",
          operator: "eq",
          status: "QUERY_ONLY",
          visualStatus: "query_only",
          badgeLabel: "",
          reason: "scope",
        },
      ],
      edited,
    ),
  ).toEqual([]);
});

it.each([
  { schema_version: "9.0.0" },
  { schema_version: "2.0.0" },
  { expression: null },
  { expression: ref("missing") },
  { expression: { operator: "not", children: [] } },
  { expression: { operator: "criterion", criterion_id: "samsung", children: null } },
  { logic_groups: [{ operator: "all_of", criterion_ids: ["samsung"] }] },
])("rejects incompatible or damaged stored scope: %j", (patch) => {
  expect(isHistoryIntent({ ...fixture(), ...patch })).toBe(false);
});

it("bounds stored trees, detects cycles and rejects soft preferences under OR", () => {
  let node: SearchExpressionOutput = ref("samsung");
  for (let i = 0; i < 9; i++) node = { operator: "not", children: [node] };
  expect(isHistoryIntent({ ...fixture(), expression: node })).toBe(false);
  const cycle: Record<string, unknown> = { operator: "not" };
  cycle.children = [cycle];
  expect(isHistoryIntent({ ...fixture(), expression: cycle })).toBe(false);
  const intent = fixture();
  expect(
    isHistoryIntent({
      ...intent,
      criteria: intent.criteria?.map((c) => ({ ...c, required: false })),
    }),
  ).toBe(false);
});

it("roundtrips the full scope through JSON history export and replay input", async () => {
  const repository = new WebLocalRepository(false);
  await repository.saveHistoryEntry({
    id: "recursive",
    rawQuery: fixture().raw_query,
    inputSource: "text",
    intent: fixture(),
    summaryText: "paired",
    appliedCount: 0,
    mappingVersion: "test",
  });
  const history = await repository.listHistory();
  const exported = JSON.parse(JSON.stringify({ schema_version: "1.0", history })) as {
    history: { intent: unknown }[];
  };
  const saved = exported.history[0]?.intent;
  expect(isHistoryIntent(saved)).toBe(true);
  if (!isHistoryIntent(saved)) throw new Error("Invalid saved fixture");
  expect(toInputIntent(saved).expression).toEqual(fixture().expression);
  await repository.close();
});
