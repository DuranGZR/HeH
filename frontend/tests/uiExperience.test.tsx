import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react-native";
import { StyleSheet } from "react-native";
import { QueryClientProvider } from "@tanstack/react-query";
import { createHehQueryClient } from "../src/api";
import SearchScreen from "../app/search";
import { CriteriaReview } from "../src/features/search/components/CriteriaReview";
import { buildCriteriaViewModels } from "../src/features/search/queryHooks";
import { VoiceEntry } from "../src/features/search/components/VoiceEntry";
import { Listening } from "../src/features/search/components/Listening";
import { PreparingSearch } from "../src/features/search/components/SearchSurface";
import { MoreScreen } from "../src/features/search/components/MoreScreen";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import {
  SpeechSessionController,
  createInitialSpeechState,
} from "../src/services/speech/stateMachine";
import type { SpeechProvider, SpeechProviderCallbacks } from "../src/services/speech/types";
import { LocalStoreProvider, WebLocalRepository } from "../src/services/storage";
import { HehThemeProvider } from "../src/theme";

const mockPush = jest.fn();
const mockBack = jest.fn();
const mockReplace = jest.fn();
let mockCanGoBack = true;
jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useLocalSearchParams: () => ({ mode: "text", q: "3000 altı siyah mont" }),
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
    back: mockBack,
    canGoBack: () => mockCanGoBack,
  }),
}));
function nativeSession() {
  let callbacks: SpeechProviderCallbacks;
  const abort = jest.fn();
  const provider: SpeechProvider = {
    isAvailable: () => true,
    supportsOnDevice: () => false,
    getPermission: async () => ({ status: "granted", canAskAgain: true }),
    requestPermission: async () => ({ status: "granted", canAskAgain: true }),
    startListening: (_locale, cb) => {
      callbacks = cb;
      return jest.fn();
    },
    stopListening: jest.fn(),
    abortListening: abort,
  };
  return { provider, abort, getCallbacks: () => callbacks };
}
describe("UI experience and privacy boundaries", () => {
  const originalEnv = { ...process.env };
  afterEach(() => {
    process.env = { ...originalEnv };
    jest.useRealTimers();
    jest.restoreAllMocks();
    mockPush.mockClear();
    mockBack.mockClear();
    mockReplace.mockClear();
    mockCanGoBack = true;
  });

  it("stops recording on navigation blur, preserves the draft and never resumes automatically", async () => {
    const native = nativeSession();
    const ready = jest.fn();
    const view = (active: boolean) => (
      <HehThemeProvider initialReduceMotion>
        <VoiceEntry
          speechProvider={native.provider}
          isActive={active}
          onTranscriptReady={ready}
          onSwitchToText={jest.fn()}
        />
      </HehThemeProvider>
    );
    const { rerender } = await render(view(true));
    await fireEvent.press(screen.getByTestId("voice-mic-toggle"));
    await act(async () => {
      native.getCallbacks().onStart();
      native.getCallbacks().onPartialResult("beyaz olmayan monitör");
    });
    expect(StyleSheet.flatten(screen.getByTestId("voice-mic-cancel").props.style).opacity).not.toBe(
      0,
    );
    await rerender(view(false));
    expect(native.abort).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("voice-transcript-input").props.value).toBe("beyaz olmayan monitör");
    await act(async () => native.getCallbacks().onFinalResult("late wrong result"));
    await rerender(view(true));
    expect(ready).not.toHaveBeenCalled();
    expect(screen.getByTestId("voice-transcript-input").props.value).toBe("beyaz olmayan monitör");
    await fireEvent.press(screen.getByTestId("voice-transcript-submit"));
    expect(ready).toHaveBeenCalledWith("beyaz olmayan monitör");
  });

  it("accepts bounded finite volume only during an active session", async () => {
    const native = nativeSession();
    const controller = new SpeechSessionController(native.provider);
    await controller.start();
    native.getCallbacks().onVolumeChange?.(0.8);
    expect(controller.getState().volumeLevel).toBeNull();
    native.getCallbacks().onStart();
    native.getCallbacks().onVolumeChange?.(1.8);
    expect(controller.getState().volumeLevel).toBe(1);
    native.getCallbacks().onVolumeChange?.(Number.NaN);
    expect(controller.getState().volumeLevel).toBe(1);
    controller.cancel();
    native.getCallbacks().onVolumeChange?.(0.5);
    expect(controller.getState().volumeLevel).toBeNull();
    controller.dispose();
  });

  it("never presents an input level meter before permission/start completes", async () => {
    await render(
      <HehThemeProvider initialReduceMotion>
        <Listening
          state={{ ...createInitialSpeechState(), status: "permission_request", volumeLevel: 0.8 }}
          onStopListening={jest.fn()}
          onCancelListening={jest.fn()}
          onSubmitEditedTranscript={jest.fn()}
          onRetryVoice={jest.fn()}
        />
      </HehThemeProvider>,
    );
    expect(screen.queryByTestId("voice-level-meter")).toBeNull();
    expect(screen.getByTestId("voice-listening-status").props.children).toContain("izni");
  });

  it("keeps the central object present immediately and only defers supporting copy", async () => {
    jest.useFakeTimers();
    const clearTimeoutSpy = jest.spyOn(globalThis, "clearTimeout");
    const { unmount } = await render(
      <HehThemeProvider initialReduceMotion>
        <PreparingSearch />
      </HehThemeProvider>,
    );
    expect(screen.getByTestId("search-orb-thinking")).toBeTruthy();
    expect(screen.queryByText("Hazırlanıyor...")).toBeNull();
    await act(async () => jest.advanceTimersByTime(119));
    expect(screen.getByTestId("search-orb-thinking")).toBeTruthy();
    expect(screen.queryByText("Hazırlanıyor...")).toBeNull();
    await act(async () => jest.advanceTimersByTime(1));
    expect(screen.getByText("Hazırlanıyor...")).toBeTruthy();
    await unmount();
    expect(clearTimeoutSpy).toHaveBeenCalled();
  });

  it("uses the stack back action and a safe parent when opened directly", async () => {
    const { rerender } = await render(
      <HehThemeProvider initialReduceMotion>
        <MoreScreen page="settings" />
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("menu-page-back"));
    expect(mockBack).toHaveBeenCalledTimes(1);
    mockCanGoBack = false;
    await rerender(
      <HehThemeProvider initialReduceMotion>
        <MoreScreen page="history" />
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("menu-page-back"));
    expect(mockReplace).toHaveBeenCalledWith("/more");
  });

  it("keeps local history intact when a clear operation is cancelled or fails", async () => {
    const repo = new WebLocalRepository(false);
    const parsed = await new MockSearchTransport().parseSearch({ text: "siyah mont" });
    await repo.saveHistoryEntry({
      id: "kept",
      rawQuery: "siyah mont",
      inputSource: "text",
      intent: parsed.intent,
      summaryText: "mont",
      appliedCount: 1,
      mappingVersion: parsed.resolution.mapping_version,
    });
    const clear = jest.spyOn(repo, "clearHistory").mockRejectedValue(new Error("disk locked"));
    const { unmount, rerender } = await render(
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={repo}>
          <MoreScreen page="history" />
        </LocalStoreProvider>
      </HehThemeProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("history-entry-kept")).toBeTruthy());
    await rerender(
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={repo}>
          <MoreScreen page="settings" />
        </LocalStoreProvider>
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("settings-clear-history"));
    await fireEvent.press(screen.getByTestId("confirm-action-cancel"));
    expect(clear).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId("settings-clear-history"));
    await fireEvent.press(screen.getByTestId("confirm-action-delete"));
    expect(await repo.listHistory()).toHaveLength(1);
    expect(
      within(screen.getByTestId("confirm-action-dialog")).getByText(/Kayıtlar silinemedi/),
    ).toBeTruthy();
    await fireEvent.press(screen.getByTestId("confirm-action-cancel"));
    expect(screen.getByText(/Geçmiş temizlenemedi/)).toBeTruthy();
    await unmount();
    await repo.close();
  });

  it("keeps the only external action in the fixed footer outside the criteria list", async () => {
    const transport = new MockSearchTransport();
    const response = await transport.parseSearch({ text: "3000 altı siyah mont" });
    globalThis.fetch = jest.fn(
      async (url: string | URL | Request, init?: RequestInit) =>
        new Response(
          JSON.stringify(
            String(url).endsWith("/resolve")
              ? await transport.resolveSearch(JSON.parse(String(init?.body)))
              : response,
          ),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        ),
    ) as typeof fetch;
    const client = createHehQueryClient();
    const { unmount } = await render(
      <QueryClientProvider client={client}>
        <HehThemeProvider initialReduceMotion>
          <SearchScreen />
        </HehThemeProvider>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("search-fixed-footer")).toBeTruthy());
    expect(
      within(screen.getByTestId("criteria-review-panel")).queryByTestId("open-trendyol-cta"),
    ).toBeNull();
    expect(
      within(screen.getByTestId("search-fixed-footer")).getByTestId("open-trendyol-cta"),
    ).toBeTruthy();
    await fireEvent.press(screen.getByTestId("remove-criterion-color-1"));
    expect(
      within(screen.getByTestId("search-fixed-footer")).getByTestId("criterion-change-message")
        .props.children,
    ).toBe("Siyah kaldırıldı.");
    await fireEvent.press(screen.getByTestId("restore-criterion-button"));
    expect(screen.getByTestId("search-back")).toBeTruthy();
    await fireEvent.press(screen.getByTestId("edit-search-query"));
    expect(screen.getByTestId("text-search-input").props.value).toBe("3000 altı siyah mont");
    expect(screen.queryByTestId("search-fixed-footer")).toBeNull();
    await fireEvent.changeText(screen.getByTestId("text-search-input"), "4000 altı siyah mont");
    await fireEvent.press(screen.getByTestId("text-search-submit"));
    await waitFor(() => expect(screen.getByTestId("search-fixed-footer")).toBeTruthy());
    expect(JSON.parse((globalThis.fetch as jest.Mock).mock.calls.at(-1)[1].body).text).toBe(
      "4000 altı siyah mont",
    );
    await unmount();
    client.clear();
  });
  it("omits unsupported conditions visually while preserving their API classification", async () => {
    const parsed = await new MockSearchTransport().parseSearch({
      text: "3000 altı nike olmasın erkek mont",
    });
    const remove = jest.fn();
    await render(
      <HehThemeProvider initialReduceMotion>
        <CriteriaReview
          resolution={parsed.resolution}
          chips={buildCriteriaViewModels(parsed.resolution)}
          summaryText="Kısmi arama"
          ctaLabel="Kısmi aramayı aç"
          isBusy={false}
          externalOpenError={null}
          onRemoveCriterion={remove}
          onPressOpenExternal={jest.fn()}
        />
      </HehThemeProvider>,
    );
    expect(screen.queryByTestId("search-guidance")).toBeNull();
    expect(screen.queryByText("Nike olmasın")).toBeNull();
    expect(screen.queryByTestId("unsupported-footer")).toBeNull();
    expect((parsed.resolution.unsupported ?? []).map((item) => item.criterion_id)).toContain(
      "brand-not-1",
    );
    expect(
      (parsed.resolution.applied_filters ?? []).map((item) => item.criterion_id),
    ).not.toContain("brand-not-1");
    expect(screen.getByText("Trendyol’da Göster")).toBeTruthy();
  });
});
