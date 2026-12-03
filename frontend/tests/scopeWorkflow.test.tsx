import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import React from "react";
import { Pressable, Text } from "react-native";
import type { SearchIntentV2Output, SearchParseResponse, SearchResolveResponse } from "../src/api";
import { CriteriaReview } from "../src/features/search/components/CriteriaReview";
import { MockSearchTransport, toInputIntent } from "../src/features/search/demoFixtures";
import { useSearchFlow } from "../src/features/search/queryHooks";
import { isHistoryIntent } from "../src/services/storage/historySnapshot";
import { HehThemeProvider } from "../src/theme";

function fixture(): SearchParseResponse {
  const intent: SearchIntentV2Output = {
    schema_version: "2.2.0",
    intent_type: "ambiguous",
    raw_query: "Samsung olursa beyaz, Dell olursa siyah monitör",
    normalized_query: "samsung olursa beyaz, dell olursa siyah monitör",
    criteria: [
      { id: "cat", field: "category", operator: "eq", value: "monitor", display_label: "Monitör" },
      { id: "samsung", field: "brand", operator: "eq", value: "samsung", display_label: "Samsung" },
      { id: "white", field: "color", operator: "eq", value: "beyaz", display_label: "Beyaz" },
      { id: "dell", field: "brand", operator: "eq", value: "dell", display_label: "Dell" },
      { id: "black", field: "color", operator: "eq", value: "siyah", display_label: "Siyah" },
    ],
    relations: [
      { kind: "conditional", source_id: "samsung", target_id: "white" },
      { kind: "conditional", source_id: "dell", target_id: "black" },
    ],
    expression: {
      operator: "all_of",
      children: [
        { operator: "criterion", criterion_id: "cat" },
        {
          operator: "any_of",
          children: [
            {
              operator: "all_of",
              children: ["samsung", "white"].map((id) => ({
                operator: "criterion",
                criterion_id: id,
              })),
            },
            {
              operator: "all_of",
              children: ["dell", "black"].map((id) => ({
                operator: "criterion",
                criterion_id: id,
              })),
            },
          ],
        },
      ],
    },
  };
  return {
    request_id: "scope",
    parser_version: "test",
    nlp_mode: "rules",
    confidence_state: "abstain",
    intent,
    resolution: {
      url: "https://www.trendyol.com/sr?q=arama",
      route_strategy: "canonical_search_query",
      mapping_version: "test",
      verification_notice: "test",
      guidance: {
        state: "clarify",
        code: "ambiguous_conditions",
        summary: "test",
        question: "Hangi seçeneği arayalım?",
        options: [
          { id: "branch-0", label: "Samsung · Beyaz" },
          { id: "branch-1", label: "Dell · Siyah" },
        ],
      },
    },
  };
}

function Harness({ transport }: { transport: MockSearchTransport }) {
  const flow = useSearchFlow({ transport });
  return (
    <HehThemeProvider initialMode="light">
      <Pressable
        onPress={() => {
          void flow.runParse("query");
        }}
      >
        <Text>Başlat</Text>
      </Pressable>
      {flow.resolution ? (
        <CriteriaReview
          resolution={flow.resolution}
          chips={flow.chips}
          summaryText={flow.summaryText ?? ""}
          ctaLabel={flow.ctaLabel}
          isBusy={flow.phase === "resolving"}
          externalOpenError={flow.externalOpenError}
          onRemoveCriterion={() => undefined}
          onPressOpenExternal={() => undefined}
          onChooseOption={(id) => {
            void flow.chooseClarification(id);
          }}
        />
      ) : null}
      <Pressable
        onPress={() => {
          void flow.restoreLastRemoved();
        }}
      >
        <Text>Geri al</Text>
      </Pressable>
    </HehThemeProvider>
  );
}

it("shows explicit choices, sends the original scope and restores it without reparsing", async () => {
  const original = fixture();
  const selected: SearchResolveResponse = {
    request_id: "selected",
    intent: {
      ...original.intent,
      schema_version: "2.0.0",
      intent_type: "product_search",
      expression: null,
      relations: [],
      criteria: original.intent.criteria?.filter((c) => ["cat", "dell", "black"].includes(c.id)),
    },
    resolution: {
      ...original.resolution,
      guidance: { state: "partial", code: "partial_support", summary: "selected" },
    },
  };
  const transport = new MockSearchTransport();
  const parse = jest.spyOn(transport, "parseSearch").mockResolvedValue(original);
  const resolve = jest
    .spyOn(transport, "resolveSearch")
    .mockImplementation(async (payload) =>
      payload.choice_id
        ? selected
        : { request_id: "undo", intent: original.intent, resolution: original.resolution },
    );
  await render(<Harness transport={transport} />);
  await fireEvent.press(screen.getByText("Başlat"));
  await screen.findByRole("button", { name: "Dell · Siyah" });
  await fireEvent.press(screen.getByRole("button", { name: "Dell · Siyah" }));
  await waitFor(() =>
    expect(resolve).toHaveBeenCalledWith(
      expect.objectContaining({ choice_id: "branch-1", intent: toInputIntent(original.intent) }),
      expect.anything(),
    ),
  );
  await fireEvent.press(screen.getByText("Geri al"));
  await screen.findByRole("button", { name: "Samsung · Beyaz" });
  expect(parse).toHaveBeenCalledTimes(1);
  expect(resolve).toHaveBeenCalledTimes(2);
});

it("retains versioned relations in history/replay and rejects damaged endpoints", () => {
  const intent = fixture().intent;
  expect(isHistoryIntent(JSON.parse(JSON.stringify(intent)))).toBe(true);
  expect(toInputIntent(intent).relations).toEqual(intent.relations);
  expect(
    isHistoryIntent({
      ...intent,
      relations: [{ kind: "conditional", source_id: "absent", target_id: "black" }],
    }),
  ).toBe(false);
  expect(isHistoryIntent({ ...intent, schema_version: "2.1.0" })).toBe(false);
  expect(isHistoryIntent({ ...intent, intent_type: "product_search" })).toBe(false);
});
