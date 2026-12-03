const initialSpeechMock = process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH;
beforeEach(() => {
  process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH = "1";
});
afterEach(() => {
  if (initialSpeechMock === undefined) delete process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH;
  else process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH = initialSpeechMock;
});
import { act, fireEvent, render, screen } from "@testing-library/react-native";
import * as ReactNative from "react-native";
import { StyleSheet } from "react-native";

import HomeScreen from "../app/index";
import { DARK_PALETTE, HehThemeProvider, LIGHT_PALETTE } from "../src/theme";

jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useRouter: () => ({ push: jest.fn() }),
}));

describe("HomeScreen", () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it("preserves the written draft when the keyboard hides and restores the mode control", async () => {
    const listeners = new Map<string, () => void>();
    const removals: jest.Mock[] = [];
    jest.spyOn(ReactNative.Keyboard, "addListener").mockImplementation((event, callback) => {
      listeners.set(event, callback as () => void);
      const remove = jest.fn();
      removals.push(remove);
      return { remove };
    });
    const { unmount } = await render(
      <HehThemeProvider initialReduceMotion>
        <HomeScreen />
      </HehThemeProvider>,
    );
    await fireEvent.press(screen.getByTestId("home-text-button"));
    await fireEvent.changeText(screen.getByTestId("text-search-input"), "Dell monitör");
    const prefix = ReactNative.Platform.OS === "ios" ? "keyboardWill" : "keyboardDid";
    await act(async () => listeners.get(`${prefix}Show`)?.());
    expect(screen.queryByTestId("home-mode-switcher")).toBeNull();
    await act(async () => listeners.get(`${prefix}Hide`)?.());
    expect(screen.getByTestId("home-mode-switcher")).toBeTruthy();
    expect(screen.getByTestId("text-search-input").props.value).toBe("Dell monitör");
    await unmount();
    removals.forEach((remove) => expect(remove).toHaveBeenCalledTimes(1));
  });

  it("renders the HeH brand and accessible tagline in light theme baseline", async () => {
    await render(
      <HehThemeProvider initialMode="light" initialReduceMotion={false}>
        <HomeScreen />
      </HehThemeProvider>,
    );

    const container = screen.getByTestId("home-screen");
    expect(StyleSheet.flatten(container.props.style).backgroundColor).toBe(
      LIGHT_PALETTE.background,
    );
    const voiceButton = screen.getByTestId("home-voice-button");
    expect(StyleSheet.flatten(voiceButton.props.style).backgroundColor).toBe(
      LIGHT_PALETTE.micSurface,
    );
    expect(screen.getByLabelText("HeH")).toBeTruthy();
    expect(screen.queryByText("Ne aradığını söyle.")).toBeNull();
    expect(screen.getByTestId("home-voice-consent-note")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sesli aramayı başlat" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Yazarak ara" })).toBeTruthy();
  });

  it("renders Thunder Navy dark tokens with accessible CTA sizing", async () => {
    await render(
      <HehThemeProvider initialMode="dark" initialReduceMotion>
        <HomeScreen />
      </HehThemeProvider>,
    );

    const container = screen.getByTestId("home-screen");
    expect(StyleSheet.flatten(container.props.style).backgroundColor).toBe(DARK_PALETTE.background);

    const voiceButton = screen.getByTestId("home-voice-button");
    const voiceStyle = StyleSheet.flatten(voiceButton.props.style);
    expect(voiceStyle.backgroundColor).toBe(DARK_PALETTE.micSurface);
    expect(voiceStyle.minHeight).toBe(48);
  });

  it("applies 20dp horizontal edge padding on compact 320x568 phone screens", async () => {
    jest.spyOn(ReactNative.Dimensions, "get").mockReturnValue({
      width: 320,
      height: 568,
      scale: 2,
      fontScale: 1,
    });

    await render(
      <HehThemeProvider initialMode="light" initialReduceMotion={false}>
        <HomeScreen />
      </HehThemeProvider>,
    );

    const frame = screen.getByTestId("home-frame");
    expect(StyleSheet.flatten(frame.props.style).paddingHorizontal).toBe(20);
  });

  it("blocks unmocked outbound fetch requests by default", async () => {
    await expect(globalThis.fetch("https://example.com")).rejects.toThrow(
      "Unmocked network fetch is forbidden in unit tests",
    );
  });
});
