import { Children, createElement, isValidElement, type ReactNode } from "react";
import * as modifiers from "@expo/ui/swift-ui/modifiers";
import type { WidgetEnvironment } from "expo-widgets";
const { runInNewContext } = jest.requireActual<{
  runInNewContext: (
    code: string,
    context: Record<string, unknown>,
    options: { timeout: number },
  ) => unknown;
}>("node:vm");
import { hehQuickSearchWidget, type HehWidgetProps } from "../widgets/HehQuickSearchWidget";

jest.mock("@expo/ui/swift-ui", () => ({
  HStack: "HStack",
  VStack: "VStack",
  Text: "WidgetText",
  Link: "WidgetLink",
}));
jest.mock("@expo/ui/swift-ui/modifiers", () => {
  const modifier =
    (name: string) =>
    (...args: unknown[]) => ({ name, args });
  return Object.fromEntries(
    [
      "accessibilityLabel",
      "background",
      "containerBackground",
      "cornerRadius",
      "font",
      "foregroundStyle",
      "frame",
      "padding",
      "widgetURL",
    ].map((name) => [name, modifier(name)]),
  );
});
jest.mock("expo-widgets", () => ({
  createWidget: (_name: string, layout: unknown, initialProps: unknown) => ({
    layout,
    initialProps,
  }),
}));

type TestWidget = {
  layout: string;
  initialProps: HehWidgetProps;
};

function renderLayout(widget: TestWidget, environment: Partial<WidgetEnvironment>): ReactNode {
  const jsx = (type: string, props: object) => createElement(type, props);
  // Exercise the actual isolated function serialized by the installed widget Babel compiler.
  const layout = runInNewContext(
    `(${widget.layout})`,
    {
      ...modifiers,
      _jsx: jsx,
      _jsxs: jsx,
      VStack: "VStack",
      HStack: "HStack",
      Text: "WidgetText",
      Link: "WidgetLink",
    },
    { timeout: 1000 },
  ) as (props: HehWidgetProps, environment: Partial<WidgetEnvironment>) => ReactNode;
  return layout(widget.initialProps, environment);
}
type NodeProps = {
  children?: ReactNode;
  destination?: string;
  modifiers?: { name: string; args: unknown[] }[];
};
function nodes(root: ReactNode): { type: unknown; props: NodeProps }[] {
  return Children.toArray(root).flatMap((child) =>
    isValidElement<NodeProps>(child)
      ? [{ type: child.type, props: child.props }, ...nodes(child.props.children)]
      : [],
  );
}

it.each([
  ["systemSmall", "light"],
  ["systemSmall", "dark"],
  ["systemMedium", "light"],
  ["systemMedium", "dark"],
] as const)(
  "%s/%s exposes two safe labelled actions, semantic fonts and iOS tap targets",
  (widgetFamily, colorScheme) => {
    const widget = hehQuickSearchWidget as unknown as TestWidget;
    const elements = nodes(renderLayout(widget, { colorScheme, widgetFamily }));
    const allModifiers = elements.flatMap((node) => node.props.modifiers ?? []);
    expect(allModifiers).toContainEqual({
      name: "containerBackground",
      args: [colorScheme === "dark" ? "#1A2238" : "#ECDFC6", "widget"],
    });
    expect(allModifiers).toContainEqual({ name: "widgetURL", args: ["heh://search?mode=voice"] });
    expect(
      allModifiers
        .filter((m) => m.name === "font")
        .every((m) => "textStyle" in (m.args[0] as object)),
    ).toBe(true);
    const links = elements.filter((node) => node.type === "WidgetLink");
    expect(links.map((node) => node.props.destination)).toEqual([
      "heh://search?mode=voice",
      "heh://search?mode=text",
    ]);
    for (const link of links) {
      expect(link.props.modifiers).toContainEqual({ name: "frame", args: [{ minHeight: 44 }] });
      expect(link.props.modifiers?.some((m) => m.name === "accessibilityLabel")).toBe(true);
    }
  },
);
