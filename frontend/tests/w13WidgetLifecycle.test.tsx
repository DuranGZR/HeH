import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import React from "react";

import { redirectSystemPath } from "../app/+native-intent";
import SearchScreen from "../app/search";
import { createHehQueryClient } from "../src/api";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import * as speech from "../src/services/speech/mockSpeechProvider";
import { getWidgetLaunchMetrics } from "../src/services/widgets/launchMetrics";
import { HehThemeProvider } from "../src/theme";

let mockFocused = true;
let mockParams: Record<string, string> = {};
const mockReplace = jest.fn();
jest.mock("expo-router", () => ({
  useIsFocused: () => mockFocused,
  useLocalSearchParams: () => mockParams,
  useRouter: () => ({ replace: mockReplace, back: jest.fn(), canGoBack: () => false }),
}));

function tap(mode: "voice" | "text", initial = false) {
  const route = redirectSystemPath({ path: `heh://search?mode=${mode}`, initial });
  mockParams = Object.fromEntries(new URL(route, "https://local.test").searchParams);
}

afterEach(() => {
  mockFocused = true;
  jest.restoreAllMocks();
  mockReplace.mockReset();
});

it("repeated text widget taps reset the previous draft without submitting it", async () => {
  const client = createHehQueryClient();
  tap("text", true);
  const tree = () => (
    <QueryClientProvider client={client}>
      <HehThemeProvider initialReduceMotion>
        <SearchScreen />
      </HehThemeProvider>
    </QueryClientProvider>
  );
  const view = await render(tree());
  try {
    await fireEvent.changeText(screen.getByTestId("text-search-input"), "private unfinished query");
    expect(screen.getByTestId("text-search-input").props.value).toBe("private unfinished query");
    tap("text");
    await view.rerender(tree());
    expect(screen.getByTestId("text-search-input").props.value).toBe("");
    expect(screen.queryByTestId("criteria-review-panel")).toBeNull();
    expect(getWidgetLaunchMetrics().samples.at(-1)?.mode).toBe("text");
  } finally {
    await view.unmount();
    client.clear();
  }
});

it("a new widget entry aborts an old HTTP parse and cannot display its late result", async () => {
  const previousMock = process.env.EXPO_PUBLIC_HEH_USE_MOCK;
  process.env.EXPO_PUBLIC_HEH_USE_MOCK = "0";
  let complete: ((response: Response) => void) | undefined;
  let signal: AbortSignal | null | undefined;
  const fetchMock = jest.fn((_input: unknown, init?: RequestInit) => {
    signal = init?.signal;
    return new Promise<Response>((resolve) => {
      complete = resolve;
    });
  });
  globalThis.fetch = fetchMock as typeof fetch;
  const client = createHehQueryClient();
  tap("text", true);
  const tree = () => (
    <QueryClientProvider client={client}>
      <HehThemeProvider initialReduceMotion>
        <SearchScreen />
      </HehThemeProvider>
    </QueryClientProvider>
  );
  const view = await render(tree());
  try {
    await fireEvent.changeText(screen.getByTestId("text-search-input"), "Sony bluetooth kulaklık");
    await fireEvent.press(screen.getByTestId("text-search-submit"));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    tap("text");
    await view.rerender(tree());
    expect(signal?.aborted).toBe(true);
    const payload = await new MockSearchTransport().parseSearch({
      text: "Sony bluetooth kulaklık",
    });
    await act(async () => {
      complete?.(
        new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    });
    expect(screen.queryByTestId("criteria-review-panel")).toBeNull();
    expect(screen.getByTestId("text-search-input").props.value).toBe("");
  } finally {
    await view.unmount();
    client.clear();
    if (previousMock === undefined) delete process.env.EXPO_PUBLIC_HEH_USE_MOCK;
    else process.env.EXPO_PUBLIC_HEH_USE_MOCK = previousMock;
  }
});

it("a warm voice re-entry cancels the old session and never starts another microphone automatically", async () => {
  const provider = new speech.MockSpeechProvider({ partialIntervalMs: 60000 });
  const permission = jest.spyOn(provider, "requestPermission");
  jest.spyOn(speech, "resolveDefaultSpeechProvider").mockReturnValue(provider);
  const client = createHehQueryClient();
  tap("voice", true);
  const tree = () => (
    <QueryClientProvider client={client}>
      <HehThemeProvider initialReduceMotion>
        <SearchScreen />
      </HehThemeProvider>
    </QueryClientProvider>
  );
  const view = await render(tree());
  try {
    expect(permission).not.toHaveBeenCalled();
    expect(provider.startCount).toBe(0);
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await waitFor(() => expect(provider.startCount).toBe(1));
    mockFocused = false;
    await view.rerender(tree());
    expect(provider.abortCount).toBeGreaterThan(0);
    mockFocused = true;
    await view.rerender(tree());
    expect(provider.startCount).toBe(1);
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await waitFor(() => expect(provider.startCount).toBe(2));
    const priorAborts = provider.abortCount;
    tap("voice");
    await view.rerender(tree());
    expect(provider.abortCount).toBeGreaterThan(priorAborts);
    expect(provider.startCount).toBe(2);
    expect(screen.getByTestId("voice-mic-toggle")).toBeTruthy();
    tap("text");
    await view.rerender(tree());
    expect(screen.getByTestId("text-search-input")).toBeTruthy();
    expect(screen.queryByTestId("voice-mic-toggle")).toBeNull();
  } finally {
    await view.unmount();
    client.clear();
  }
});

it("a denied widget voice request keeps a usable text fallback", async () => {
  const provider = new speech.MockSpeechProvider({
    permission: { status: "denied", canAskAgain: false },
  });
  jest.spyOn(speech, "resolveDefaultSpeechProvider").mockReturnValue(provider);
  const client = createHehQueryClient();
  tap("voice", true);
  const view = await render(
    <QueryClientProvider client={client}>
      <HehThemeProvider initialMode="dark" initialReduceMotion>
        <SearchScreen />
      </HehThemeProvider>
    </QueryClientProvider>,
  );
  try {
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await waitFor(() => expect(screen.getByTestId("voice-open-settings-button")).toBeTruthy());
    expect(provider.startCount).toBe(0);
    await fireEvent.press(screen.getByTestId("voice-fallback-text-button"));
    expect(mockReplace).toHaveBeenCalledWith({ pathname: "/search", params: { mode: "text" } });
  } finally {
    await view.unmount();
    client.clear();
  }
});
