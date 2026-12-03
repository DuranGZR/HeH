import { fireEvent, render, screen, within } from "@testing-library/react-native";
import { StyleSheet } from "react-native";
import { ModeSwitch, SearchHeader } from "../src/features/search/components/SearchSurface";
import { CriteriaReview } from "../src/features/search/components/CriteriaReview";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { buildCriteriaViewModels } from "../src/features/search/queryHooks";
import { buildCriteriaGroupViewModels } from "../src/features/search/criteriaAst";
import { groupHistoryByDay } from "../src/features/search/historyPresentation";
import type { SearchHistoryEntry } from "../src/services/storage/types";
import { HehThemeProvider } from "../src/theme";

it("keeps grouped header actions independent while editing is disabled", async () => {
  const edit = jest.fn();
  const more = jest.fn();
  await render(
    <HehThemeProvider initialReduceMotion>
      <SearchHeader onMore={more} onEditQuery={edit} editingDisabled />
    </HehThemeProvider>,
  );
  const actions = within(screen.getByTestId("search-action-group"));
  await fireEvent.press(actions.getByTestId("edit-search-query"));
  expect(edit).not.toHaveBeenCalled();
  await fireEvent.press(actions.getByTestId("home-more-button"));
  expect(more).toHaveBeenCalledTimes(1);
});

it("moves the shared mode selection immediately with Reduce Motion and preserves actions", async () => {
  const text = jest.fn();
  const voice = jest.fn();
  const view = (mode: "voice" | "text") => (
    <HehThemeProvider initialReduceMotion>
      <ModeSwitch mode={mode} onText={text} onVoice={voice} />
    </HehThemeProvider>
  );
  const { rerender } = await render(view("voice"));
  const selectionX = () =>
    StyleSheet.flatten(screen.getByTestId("home-mode-selection").props.style).transform[0]
      .translateX;
  expect(selectionX()).toBe(104);
  await fireEvent.press(screen.getByTestId("home-text-button"));
  expect(text).toHaveBeenCalledTimes(1);
  await rerender(view("text"));
  expect(selectionX()).toBe(0);
  expect(screen.getByTestId("home-text-button").props.accessibilityState.selected).toBe(true);
  expect(screen.getByTestId("home-mode-voice-button").props.accessibilityState.selected).toBe(
    false,
  );
  await fireEvent.press(screen.getByTestId("home-mode-voice-button"));
  expect(voice).toHaveBeenCalledTimes(1);
});

it("separates option-label editing from option removal", async () => {
  const parsed = await new MockSearchTransport().parseSearch({ text: "sony veya jbl kulaklık" });
  const chips = buildCriteriaViewModels(parsed.resolution);
  const groups = buildCriteriaGroupViewModels(chips, parsed.intent);
  const edit = jest.fn();
  const remove = jest.fn();
  await render(
    <HehThemeProvider initialReduceMotion>
      <CriteriaReview
        resolution={parsed.resolution}
        chips={chips}
        groups={groups}
        summaryText="Kulaklık"
        ctaLabel="Trendyol'da göster"
        isBusy={false}
        externalOpenError={null}
        onRemoveCriterion={jest.fn()}
        onRemoveOrOption={remove}
        onEditQuery={edit}
        onPressOpenExternal={jest.fn()}
      />
    </HehThemeProvider>,
  );
  const option = groups.flatMap((group) => group.items).flatMap((item) => item.orOptions)[0];
  if (!option) throw new Error("Expected an OR fixture");
  await fireEvent.press(screen.getByLabelText(`${option.label} seçeneğini düzenle`));
  expect(edit).toHaveBeenCalledTimes(1);
  expect(remove).not.toHaveBeenCalled();
  await fireEvent.press(screen.getByLabelText(`${option.label} seçeneğini çıkar`));
  expect(remove).toHaveBeenCalledTimes(1);
});

it("groups local days across a year boundary, sorts newest first, and preserves input order", async () => {
  const parsed = await new MockSearchTransport().parseSearch({ text: "mont" });
  const make = (id: string, createdAt: number): SearchHistoryEntry => ({
    id,
    createdAt,
    rawQuery: "mont",
    inputSource: "text",
    intent: parsed.intent,
    summaryText: "Mont",
    appliedCount: 0,
    mappingVersion: parsed.resolution.mapping_version,
  });
  const old = make("old", new Date(2025, 11, 30, 23).getTime());
  const yesterday = make("yesterday", new Date(2025, 11, 31, 23).getTime());
  const early = make("early", new Date(2026, 0, 1, 0, 1).getTime());
  const latest = make("latest", new Date(2026, 0, 1, 10).getTime());
  const entries = [old, early, yesterday, latest];
  const groups = groupHistoryByDay(entries, new Date(2026, 0, 1, 12).getTime());
  expect(groups.map((group) => [group.label, group.entries.map((entry) => entry.id)])).toEqual([
    ["Bugün", ["latest", "early"]],
    ["Dün", ["yesterday"]],
    ["Önceki aramalar", ["old"]],
  ]);
  expect(entries.map((entry) => entry.id)).toEqual(["old", "early", "yesterday", "latest"]);
  expect(groupHistoryByDay([], new Date(2026, 0, 1).getTime())).toEqual([]);
});
