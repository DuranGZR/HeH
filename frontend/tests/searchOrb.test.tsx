import { act, render, screen } from "@testing-library/react-native";
import { Animated, AppState, StyleSheet, type AppStateStatus } from "react-native";

import { SearchOrb } from "../src/features/search/components/SearchOrb";
import { HehThemeProvider } from "../src/theme";

afterEach(() => jest.restoreAllMocks());

it("only displays a measured audio meter for finite listening input", async () => {
  const view = (volumeLevel: number | null, state: "listening" | "thinking" = "listening") => (
    <HehThemeProvider initialReduceMotion>
      <SearchOrb size={240} state={state} volumeLevel={volumeLevel} />
    </HehThemeProvider>
  );
  const { rerender } = await render(view(null));
  expect(screen.queryByTestId("voice-level-meter")).toBeNull();
  await rerender(view(Number.NaN));
  expect(screen.queryByTestId("voice-level-meter")).toBeNull();
  await rerender(view(2));
  const middleScale = () =>
    StyleSheet.flatten(screen.getByTestId("voice-level-bar-2").props.style).transform[0].scaleY;
  expect(middleScale()).toBe(1);
  await rerender(view(-1));
  expect(middleScale()).toBe(0.12);
  await rerender(view(0.8, "thinking"));
  expect(screen.queryByTestId("voice-level-meter")).toBeNull();
});

it("stops activity loops in the background, when inactive and on unmount", async () => {
  let stateChanged: ((state: AppStateStatus) => void) | undefined;
  const remove = jest.fn();
  jest.spyOn(AppState, "addEventListener").mockImplementation((_event, callback) => {
    stateChanged = callback;
    return { remove };
  });
  const start = jest.fn();
  const stop = jest.fn();
  const loop = jest.spyOn(Animated, "loop").mockReturnValue({ start, stop, reset: jest.fn() });
  const view = (active: boolean) => (
    <HehThemeProvider initialReduceMotion={false}>
      <SearchOrb size={240} state="thinking" active={active} />
    </HehThemeProvider>
  );
  const { rerender, unmount } = await render(view(true));
  expect(start).toHaveBeenCalledTimes(1);
  await act(async () => stateChanged?.("background"));
  expect(stop).toHaveBeenCalledTimes(1);
  await act(async () => stateChanged?.("active"));
  expect(start).toHaveBeenCalledTimes(2);
  await rerender(view(false));
  expect(stop).toHaveBeenCalledTimes(2);
  expect(loop).toHaveBeenCalledTimes(2);
  await unmount();
  expect(remove).toHaveBeenCalled();
});

it("does not run decorative loops when Reduce Motion is enabled", async () => {
  const loop = jest.spyOn(Animated, "loop");
  await render(
    <HehThemeProvider initialReduceMotion>
      <SearchOrb size={240} state="thinking" />
    </HehThemeProvider>,
  );
  expect(screen.getByTestId("search-orb-thinking")).toBeTruthy();
  expect(loop).not.toHaveBeenCalled();
});
