import { fireEvent, render, screen } from "@testing-library/react-native";
import { Pressable, Text } from "react-native";

import { createHehQueryClient, type SearchGuidance } from "../src/api";
import { CriteriaReview } from "../src/features/search/components/CriteriaReview";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { useSearchFlow } from "../src/features/search/queryHooks";
import { HehThemeProvider } from "../src/theme";

describe("NLP clarification and honest partial search", () => {
  it.each(["clarify", "partial"] as const)(
    "shows guidance and enforces %s handoff semantics even outside the CTA",
    async (state) => {
      const client = createHehQueryClient();
      const transport = new MockSearchTransport();
      const original = transport.parseSearch.bind(transport);
      const openUrl = jest.fn(async () => undefined);
      const editQuery = jest.fn();
      const guidance: SearchGuidance = {
        state,
        code: state === "clarify" ? "ambiguous_conditions" : "partial_support",
        summary: "Bir koşul uygulanamadı.",
        question: state === "clarify" ? "Hangi fiyat sınırını istiyorsun?" : null,
        criterion_ids: [],
      };
      jest.spyOn(transport, "parseSearch").mockImplementation(async (payload) => {
        const result = await original(payload);
        return {
          ...result,
          resolution: { ...result.resolution, guidance, search_text: "ips usb-c" },
        };
      });
      function Harness() {
        const flow = useSearchFlow({ transport, queryClient: client, openUrl });
        return (
          <HehThemeProvider initialMode="light" initialReduceMotion>
            <Pressable
              testID="parse"
              onPress={() => void flow.runParse("3000 altı nike olmasın erkek mont")}
            >
              <Text>Parse</Text>
            </Pressable>
            <Pressable testID="direct-open" onPress={() => void flow.openExternalResult()}>
              <Text>Direct open</Text>
            </Pressable>
            {flow.resolution && flow.summaryText ? (
              <CriteriaReview
                resolution={flow.resolution}
                chips={flow.chips}
                groups={flow.criteriaGroups}
                summaryText={flow.summaryText}
                ctaLabel={flow.ctaLabel}
                isBusy={false}
                warnings={["Fiyat koşulunu kontrol et."]}
                externalOpenError={flow.externalOpenError}
                onRemoveCriterion={() => undefined}
                onPressOpenExternal={() => void flow.openExternalResult()}
                onEditQuery={editQuery}
              />
            ) : null}
          </HehThemeProvider>
        );
      }
      try {
        await render(<Harness />);
        await fireEvent.press(screen.getByTestId("parse"));
        expect(screen.queryByTestId("search-guidance")).toBeNull();
        expect(screen.queryByTestId("search-details-toggle")).toBeNull();
        expect(screen.queryByTestId("search-text-preview")).toBeNull();
        expect(screen.queryByText("Fiyat koşulunu kontrol et.")).toBeNull();
        if (state === "clarify") {
          expect(screen.getByText("Hangi fiyat sınırını istiyorsun?")).toBeTruthy();
          expect(screen.queryByTestId("open-trendyol-cta")).toBeNull();
          expect(
            screen.getByTestId("clarification-edit-query").props.accessibilityState.disabled,
          ).toBe(false);
          await fireEvent.press(screen.getByTestId("clarification-edit-query"));
          expect(editQuery).toHaveBeenCalledTimes(1);
        }
        await fireEvent.press(screen.getByTestId("direct-open"));
        expect(openUrl).toHaveBeenCalledTimes(state === "clarify" ? 0 : 1);
      } finally {
        client.clear();
        jest.restoreAllMocks();
      }
    },
  );
});
