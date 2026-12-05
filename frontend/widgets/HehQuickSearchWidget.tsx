import { HStack, Link, Text, VStack } from "@expo/ui/swift-ui";
import {
  accessibilityLabel,
  background,
  containerBackground,
  cornerRadius,
  font,
  foregroundStyle,
  frame,
  padding,
  widgetURL,
} from "@expo/ui/swift-ui/modifiers";
import { createWidget, type WidgetEnvironment } from "expo-widgets";

export type HehWidgetProps = Record<string, never>;

/** The widget compiler isolates this function; only its supplied UI globals are available. */
/* istanbul ignore next -- Serialized widget code cannot capture Jest coverage globals. */
function HehQuickSearchLayout(_props: HehWidgetProps, environment: WidgetEnvironment) {
  "widget";
  const dark = environment.colorScheme === "dark";
  const backgroundColor = dark ? "#000000" : "#FFFFFF";
  const text = dark ? "#FFFFFF" : "#000000";
  const medium = environment.widgetFamily === "systemMedium";
  const Actions = medium ? HStack : VStack;
  return (
    <VStack
      alignment="leading"
      spacing={medium ? 8 : 4}
      modifiers={[
        padding({ all: medium ? 14 : 10 }),
        containerBackground(backgroundColor, "widget"),
        widgetURL("heh://search?mode=voice"),
      ]}
    >
      <Text modifiers={[font({ textStyle: "title3", weight: "bold" }), foregroundStyle(text)]}>
        HeH
      </Text>
      <Actions spacing={medium ? 10 : 4}>
        <Link
          label="Sesli Ara"
          destination="heh://search?mode=voice"
          modifiers={[
            font({ textStyle: "subheadline" }),
            padding({ horizontal: medium ? 14 : 8, vertical: 4 }),
            frame({ minHeight: 44 }),
            background(text),
            cornerRadius(12),
            foregroundStyle(backgroundColor),
            accessibilityLabel("Sesli aramayı aç"),
          ]}
        />
        <Link
          label="Yazarak Ara"
          destination="heh://search?mode=text"
          modifiers={[
            font({ textStyle: "subheadline" }),
            padding({ horizontal: medium ? 14 : 8, vertical: 4 }),
            frame({ minHeight: 44 }),
            background(dark ? "#232C47" : "#F5ECDA"),
            cornerRadius(12),
            foregroundStyle(text),
            accessibilityLabel("Yazarak aramayı aç"),
          ]}
        />
      </Actions>
    </VStack>
  );
}

export const hehQuickSearchWidget = createWidget<HehWidgetProps>(
  "HehQuickSearch",
  HehQuickSearchLayout,
  {},
);
