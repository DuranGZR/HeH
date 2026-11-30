import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import React from "react";

import SearchScreen from "../app/search";
import { createHehQueryClient } from "../src/api";
import { updatePriceCriterionInIntent } from "../src/features/search/criteriaAst";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { LocalStoreProvider, WebLocalRepository } from "../src/services/storage";
import { HehThemeProvider } from "../src/theme";

let mockParams: Record<string, string> = {};
const mockReplace = jest.fn((route: { params: Record<string, string> }) => {
  mockParams = route.params;
});
jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useLocalSearchParams: () => mockParams,
  useRouter: () => ({ replace: mockReplace, back: jest.fn(), canGoBack: () => false }),
}));

it("replays saved edits by record route without parsing the old query again", async () => {
  const previousMock = process.env.EXPO_PUBLIC_HEH_USE_MOCK;
  process.env.EXPO_PUBLIC_HEH_USE_MOCK = "1";
  const repo = new WebLocalRepository(false);
  const client = createHehQueryClient();
  const original = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  const edited = updatePriceCriterionInIntent(original.intent, "price-1", "1500", "2500");
  if (!edited) throw new Error("Fixture requires edited criteria");
  await repo.saveHistoryEntry({
    id: "saved-edits",
    rawQuery: original.intent.raw_query,
    inputSource: "text",
    intent: edited,
    summaryText: "edited",
    appliedCount: 2,
    mappingVersion: original.resolution.mapping_version,
  });
  mockParams = { mode: "text", q: original.intent.raw_query };
  mockReplace.mockClear();
  const parse = jest.spyOn(MockSearchTransport.prototype, "parseSearch");
  try {
    await render(
      <QueryClientProvider client={client}>
        <HehThemeProvider initialReduceMotion>
          <LocalStoreProvider repository={repo}>
            <SearchScreen />
          </LocalStoreProvider>
        </HehThemeProvider>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(screen.getByText("0-3000 TL")).toBeTruthy());
    await fireEvent.press(screen.getByTestId("home-more-button"));
    await fireEvent.press(screen.getByTestId("more-item-history"));
    await fireEvent.press(screen.getByTestId("history-replay-saved-edits"));
    expect(mockReplace).toHaveBeenCalledWith({
      pathname: "/search",
      params: { mode: "text", replayId: "saved-edits" },
    });
    await waitFor(() => expect(screen.getByText("1500-2500 TL")).toBeTruthy());
    expect(parse).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("0-3000 TL")).toBeNull();
  } finally {
    parse.mockRestore();
    client.clear();
    await repo.close();
    if (previousMock === undefined) delete process.env.EXPO_PUBLIC_HEH_USE_MOCK;
    else process.env.EXPO_PUBLIC_HEH_USE_MOCK = previousMock;
  }
});
