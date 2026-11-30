import { act, renderHook, waitFor } from "@testing-library/react-native";
import { AppState, type AppStateStatus } from "react-native";
import type { SearchApiTransport, SearchParseResponse } from "../src/api";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { useSearchFlow } from "../src/features/search/queryHooks";

afterEach(() => jest.restoreAllMocks());

it("cancels background work, ignores its late result, and waits for explicit foreground retry", async () => {
  let onState: ((state: AppStateStatus) => void) | undefined;
  const remove = jest.fn();
  jest.spyOn(AppState, "addEventListener").mockImplementation((_event, listener) => {
    onState = listener;
    return { remove };
  });
  const base = new MockSearchTransport();
  let finish: ((response: SearchParseResponse) => void) | undefined;
  let signal: AbortSignal | undefined;
  const parse = jest
    .fn<
      ReturnType<SearchApiTransport["parseSearch"]>,
      Parameters<SearchApiTransport["parseSearch"]>
    >()
    .mockImplementationOnce((_payload, current) => {
      signal = current;
      return new Promise((resolve) => {
        finish = resolve;
      });
    })
    .mockImplementation((payload) => base.parseSearch(payload));
  const transport: SearchApiTransport = {
    parseSearch: parse,
    resolveSearch: (payload) => base.resolveSearch(payload),
  };
  const view = await renderHook(() => useSearchFlow({ transport }));
  try {
    let pending: Promise<void> | undefined;
    await act(async () => {
      pending = view.result.current.runParse("siyah mont");
    });
    await waitFor(() => expect(signal).toBeDefined());
    await act(async () => {
      onState?.("background");
    });
    expect(signal?.aborted).toBe(true);
    expect(view.result.current.phase).toBe("idle");
    await act(async () => {
      finish?.(await base.parseSearch({ text: "siyah mont" }));
      await pending;
      onState?.("active");
    });
    expect(view.result.current.intent).toBeNull();
    expect(parse).toHaveBeenCalledTimes(1);
    await act(async () => {
      await view.result.current.runParse("sony kulaklık");
    });
    expect(view.result.current.intent?.raw_query).toBe("sony kulaklık");
  } finally {
    await view.unmount();
  }
  expect(remove).toHaveBeenCalled();
});

it("recovers after an offline failure without replaying the previous error or creating duplicate requests", async () => {
  const base = new MockSearchTransport();
  const parse = jest
    .fn<
      ReturnType<SearchApiTransport["parseSearch"]>,
      Parameters<SearchApiTransport["parseSearch"]>
    >()
    .mockRejectedValueOnce(new TypeError("offline"))
    .mockImplementation((payload) => base.parseSearch(payload));
  const view = await renderHook(() =>
    useSearchFlow({
      transport: { parseSearch: parse, resolveSearch: (payload) => base.resolveSearch(payload) },
    }),
  );
  try {
    await act(async () => {
      await view.result.current.runParse("siyah mont");
    });
    expect(view.result.current.phase).toBe("error");
    await act(async () => {
      await view.result.current.runParse("sony kulaklık");
    });
    expect(view.result.current.phase).toBe("reviewing");
    expect(view.result.current.errorMessage).toBeNull();
    expect(parse).toHaveBeenCalledTimes(2);
  } finally {
    await view.unmount();
  }
});
