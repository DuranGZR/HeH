const initialSpeechMock = process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH;
beforeEach(() => {
  process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH = "1";
});
afterEach(() => {
  if (initialSpeechMock === undefined) delete process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH;
  else process.env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH = initialSpeechMock;
});
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";

import { MoreScreen } from "../src/features/search/components/MoreScreen";
import { LocalStoreProvider, WebLocalRepository } from "../src/services/storage";
import HomeScreen from "../app/index";
import { TextSearchComposer } from "../src/features/search/components/TextSearchComposer";
import { MAX_SEARCH_QUERY_LENGTH, canSubmitSearchQuery } from "../src/features/search/types";
import { HehThemeProvider } from "../src/theme";

const mockPush = jest.fn();
jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useRouter: () => ({ push: mockPush, back: jest.fn(), canGoBack: () => true }),
}));

describe("D07 Home, Text Composer & Overflow Prototype", () => {
  it("validates blank and over-limit queries consistently with backend", () => {
    expect(canSubmitSearchQuery("")).toBe(false);
    expect(canSubmitSearchQuery("   \n\t  ")).toBe(false);
    expect(canSubmitSearchQuery("3000 altı siyah mont")).toBe(true);
    expect(canSubmitSearchQuery("a".repeat(MAX_SEARCH_QUERY_LENGTH))).toBe(true);
    expect(canSubmitSearchQuery("a".repeat(MAX_SEARCH_QUERY_LENGTH + 1))).toBe(false);
  });

  it("switches to inline text composer on home and keeps submit disabled on whitespace", async () => {
    await render(
      <HehThemeProvider initialMode="light" initialReduceMotion>
        <HomeScreen />
      </HehThemeProvider>,
    );

    expect(screen.getByTestId("home-voice-button")).toBeTruthy();
    expect(screen.queryByTestId("text-search-composer")).toBeNull();

    await fireEvent.press(screen.getByTestId("home-text-button"));

    expect(screen.getByTestId("text-search-composer")).toBeTruthy();
    const submitBtn = screen.getByTestId("text-search-submit");
    expect(submitBtn.props.accessibilityState).toEqual(expect.objectContaining({ disabled: true }));

    await fireEvent.changeText(screen.getByTestId("text-search-input"), "   ");
    expect(screen.getByTestId("text-search-submit").props.accessibilityState).toEqual(
      expect.objectContaining({ disabled: true }),
    );

    await fireEvent.changeText(screen.getByTestId("text-search-input"), "2000 üstü nike ayakkabı");
    expect(screen.getByTestId("text-search-submit").props.accessibilityState).toEqual(
      expect.objectContaining({ disabled: false }),
    );

    await fireEvent.press(screen.getByTestId("text-search-clear"));
    expect(screen.getByTestId("text-search-input").props.value).toBe("");
  });

  it("routes the menu and child pages through the stack and keeps theme choices accessible", async () => {
    const repository = new WebLocalRepository(false);
    const view = (page: "home" | "menu" | "privacy" | "settings") => (
      <HehThemeProvider initialMode="light" initialReduceMotion>
        <LocalStoreProvider repository={repository}>
          {page === "home" ? <HomeScreen /> : <MoreScreen key={page} page={page} />}
        </LocalStoreProvider>
      </HehThemeProvider>
    );
    const { rerender } = await render(view("home"));
    await fireEvent.press(screen.getByTestId("home-more-button"));
    expect(mockPush).toHaveBeenCalledWith("/more");
    await rerender(view("menu"));
    expect(screen.getByTestId("more-menu-sheet")).toBeTruthy();
    await fireEvent.press(screen.getByTestId("more-item-privacy"));
    expect(mockPush).toHaveBeenCalledWith("/more/privacy");
    await rerender(view("privacy"));
    expect(screen.getByText(/HeH bağımsız bir Türkçe ürün arama asistanıdır/)).toBeTruthy();
    await rerender(view("settings"));
    await fireEvent.press(screen.getByTestId("settings-theme"));
    await fireEvent.press(screen.getByTestId("theme-option-dark"));
    await waitFor(() =>
      expect(screen.getByTestId("theme-option-dark").props.accessibilityState).toEqual(
        expect.objectContaining({ selected: true }),
      ),
    );
  });

  it("renders inline error banner transparently inside TextSearchComposer", async () => {
    const onSubmit = jest.fn();
    await render(
      <HehThemeProvider initialMode="dark" initialReduceMotion>
        <TextSearchComposer
          errorMessage="Bağlantı yok. Tekrar dene."
          onChangeQuery={jest.fn()}
          onSubmit={onSubmit}
          query="kulaklık"
        />
      </HehThemeProvider>,
    );

    expect(screen.getByTestId("text-search-error")).toBeTruthy();
    expect(screen.getByText("Bağlantı yok. Tekrar dene.")).toBeTruthy();
  });
});
