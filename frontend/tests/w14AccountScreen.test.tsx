import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { useState } from "react";
import AccountScreen from "../app/account";
import SearchScreen from "../app/search";
import { AccountContext, type AccountContextValue } from "../src/services/account/context";
import { HehApiClient, createHehQueryClient } from "../src/api";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { updatePriceCriterionInIntent } from "../src/features/search/criteriaAst";
import { shareHistoryExport } from "../src/services/account/export";
import { LocalStoreProvider, WebLocalRepository } from "../src/services/storage";
import { HehThemeProvider } from "../src/theme";

let mockParams: Record<string, string> = {};
const mockPush = jest.fn();
const mockReplace = jest.fn();
jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useLocalSearchParams: () => mockParams,
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
    setParams: jest.fn(),
    canGoBack: () => false,
  }),
}));
jest.mock("../src/services/account/export", () => ({
  shareHistoryExport: jest.fn(async () => {}),
}));

function value(overrides?: Partial<AccountContextValue>): AccountContextValue {
  const unavailable = jest.fn(async () => {
    throw new Error("not configured");
  });
  return {
    ready: true,
    configured: false,
    user: null,
    error: null,
    sendCode: unavailable,
    verifyCode: unavailable,
    completeCallback: unavailable,
    signOut: jest.fn(async () => {}),
    request: unavailable,
    stageReplay: jest.fn(() => "cloud-1"),
    getReplay: () => null,
    ...overrides,
  };
}
afterEach(() => {
  jest.restoreAllMocks();
  jest.clearAllMocks();
  mockParams = {};
});

it("guest exports fresh local data without a login or a network request", async () => {
  const repo = new WebLocalRepository(false);
  const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  await repo.initialize();
  await repo.saveHistoryEntry({
    id: "local-1",
    rawQuery: parsed.intent.raw_query,
    intent: parsed.intent,
    summaryText: "Mont",
    inputSource: "text",
    appliedCount: 1,
    mappingVersion: "v1",
  });
  const spy = jest.spyOn(HehApiClient.prototype, "getAccountStatus");
  const view = await render(
    <HehThemeProvider initialReduceMotion>
      <LocalStoreProvider repository={repo}>
        <AccountContext.Provider value={value()}>
          <AccountScreen />
        </AccountContext.Provider>
      </LocalStoreProvider>
    </HehThemeProvider>,
  );
  try {
    await waitFor(() => expect(screen.getByTestId("account-export-local")).toBeTruthy());
    await fireEvent.press(screen.getByTestId("account-export-local"));
    await waitFor(() => expect(shareHistoryExport).toHaveBeenCalled());
    const json = (shareHistoryExport as jest.Mock).mock.calls[0]?.[0] as string;
    expect(JSON.parse(json).history[0].id).toBe("local-1");
    expect(json).not.toContain("access_token");
    expect(spy).not.toHaveBeenCalled();
    expect(screen.queryByTestId("account-email")).toBeNull();
    jest.spyOn(Date, "now").mockReturnValue(Date.now() + 31 * 86400000);
    await fireEvent.press(screen.getByTestId("account-export-local"));
    await waitFor(() => expect(shareHistoryExport).toHaveBeenCalledTimes(2));
    expect(
      JSON.parse((shareHistoryExport as jest.Mock).mock.calls[1]?.[0] as string).history,
    ).toEqual([]);
  } finally {
    await view.unmount();
    await repo.close();
  }
});

it("login never uploads history until consent and an explicit selection", async () => {
  jest.spyOn(HehApiClient.prototype, "getAccountStatus").mockResolvedValue({ available: true });
  const repo = new WebLocalRepository(false);
  await repo.initialize();
  const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  await repo.saveHistoryEntry({
    id: "local-1",
    rawQuery: parsed.intent.raw_query,
    intent: parsed.intent,
    summaryText: "Mont",
    inputSource: "text",
    appliedCount: 1,
    mappingVersion: "v1",
  });
  const profile = {
    id: "alice",
    history_sync_enabled: false,
    deletion_pending: false,
    theme_preference: "system",
  };
  const request = jest.fn(
    async (path: string, method = "GET", body?: { history_sync_enabled: boolean }) => {
      if (path.endsWith("/preferences"))
        return { ...profile, history_sync_enabled: body?.history_sync_enabled };
      if (path === "/api/v1/account") return profile;
      if (path === "/api/v1/history" && method === "GET") return { items: [] };
      return {};
    },
  );
  const auth = value({
    configured: true,
    user: { id: "alice", email: "alice@example.invalid" },
    request: request as AccountContextValue["request"],
  });
  const view = await render(
    <HehThemeProvider initialReduceMotion>
      <LocalStoreProvider repository={repo}>
        <AccountContext.Provider value={auth}>
          <AccountScreen />
        </AccountContext.Provider>
      </LocalStoreProvider>
    </HehThemeProvider>,
  );
  try {
    await waitFor(() => expect(screen.getByTestId("account-consent")).toBeTruthy());
    expect(request.mock.calls.some((call) => call[1] === "POST")).toBe(false);
    expect(screen.queryByTestId("account-sync")).toBeNull();
    await fireEvent.press(screen.getByTestId("account-consent"));
    await waitFor(() => expect(screen.getByTestId("account-sync")).toBeTruthy());
    expect(screen.getByTestId("account-sync").props.accessibilityState.disabled).toBe(true);
    await fireEvent.press(screen.getByTestId("account-select-local-1"));
    await fireEvent.press(screen.getByTestId("account-sync"));
    await waitFor(() =>
      expect(request).toHaveBeenCalledWith(
        "/api/v1/history",
        "POST",
        expect.objectContaining({
          client_id: "local-1",
          mapping_version: "v1",
          intent: parsed.intent,
        }),
      ),
    );
    expect(request.mock.calls.filter((call) => call[1] === "POST")).toHaveLength(1);
  } finally {
    await view.unmount();
    await repo.close();
  }
});

it("pending deletion is never labelled complete or signed out", async () => {
  const profile = {
    id: "alice",
    history_sync_enabled: false,
    deletion_pending: false,
    theme_preference: "system",
  };
  const request = jest.fn(async (path: string) =>
    path.endsWith("/deletion")
      ? { status: "pending" }
      : path === "/api/v1/history"
        ? { items: [] }
        : profile,
  );
  const auth = value({
    configured: true,
    user: { id: "alice", email: "alice@example.invalid" },
    request: request as AccountContextValue["request"],
  });
  const view = await render(
    <HehThemeProvider initialReduceMotion>
      <AccountContext.Provider value={auth}>
        <AccountScreen />
      </AccountContext.Provider>
    </HehThemeProvider>,
  );
  try {
    await waitFor(() => expect(screen.getByTestId("account-delete")).toBeTruthy());
    expect(screen.getByTestId("account-delete").props.accessibilityState.disabled).toBe(true);
    await fireEvent.changeText(screen.getByTestId("account-delete-confirm"), "SİL");
    await fireEvent.press(screen.getByTestId("account-delete"));
    await waitFor(() => expect(screen.getByText(/Hesap silme işlemi bekliyor/)).toBeTruthy());
    expect(auth.signOut).not.toHaveBeenCalled();
  } finally {
    await view.unmount();
  }
});

it("cloud replay preserves edited criteria, bypasses NLP and never copies into shared local history", async () => {
  const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  const edited = updatePriceCriterionInIntent(parsed.intent, "price-1", "1500", "2500");
  if (!edited) throw new Error("Expected a price criterion");
  const entry = {
    id: "cloud-1",
    rawQuery: parsed.intent.raw_query,
    intent: edited,
    summaryText: "Mont",
    inputSource: "text" as const,
    appliedCount: 1,
    mappingVersion: "old",
    createdAt: Date.now(),
  };
  mockParams = { mode: "text", cloudReplay: "cloud-1" };
  const previous = process.env.EXPO_PUBLIC_HEH_USE_MOCK;
  process.env.EXPO_PUBLIC_HEH_USE_MOCK = "1";
  const repo = new WebLocalRepository(false);
  await repo.initialize();
  const save = jest.spyOn(repo, "saveHistoryEntry");
  const parse = jest.spyOn(MockSearchTransport.prototype, "parseSearch");
  const queryClient = createHehQueryClient();
  const auth = value({
    user: { id: "alice", email: "alice@example.invalid" },
    getReplay: () => entry,
  });
  function Scope() {
    const [owner, setOwner] = useState("alice");
    return (
      <AccountContext.Provider
        value={{
          ...auth,
          user: { id: owner, email: "" },
          getReplay: () => (owner === "alice" ? entry : null),
        }}
      >
        <TextOwner change={() => setOwner("bob")} />
        <SearchScreen />
      </AccountContext.Provider>
    );
  }
  const view = await render(
    <QueryClientProvider client={queryClient}>
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={repo}>
          <Scope />
        </LocalStoreProvider>
      </HehThemeProvider>
    </QueryClientProvider>,
  );
  try {
    await waitFor(() => expect(screen.getByTestId("criteria-review-panel")).toBeTruthy());
    expect(screen.getByText("1.500-2.500 TL")).toBeTruthy();
    expect(parse).not.toHaveBeenCalled();
    expect(save).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId("switch-owner"));
    await waitFor(() => expect(screen.queryByTestId("criteria-review-panel")).toBeNull());
  } finally {
    await view.unmount();
    queryClient.clear();
    await repo.close();
    if (previous === undefined) delete process.env.EXPO_PUBLIC_HEH_USE_MOCK;
    else process.env.EXPO_PUBLIC_HEH_USE_MOCK = previous;
  }
});

import { Pressable, Text } from "react-native";
function TextOwner({ change }: { change: () => void }) {
  return (
    <Pressable testID="switch-owner" onPress={change}>
      <Text>Switch</Text>
    </Pressable>
  );
}
