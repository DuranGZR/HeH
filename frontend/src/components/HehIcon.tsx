import Svg, { Circle, Path, Rect } from "react-native-svg";

export type HehIconName =
  | "bag"
  | "mic"
  | "keyboard"
  | "wave"
  | "more"
  | "close"
  | "back"
  | "next"
  | "external"
  | "clock"
  | "settings"
  | "info"
  | "moon"
  | "globe"
  | "trash"
  | "shirt"
  | "coins"
  | "stop"
  | "tag"
  | "ruler"
  | "shoe"
  | "headphones"
  | "sparkles"
  | "arrowRight";

const paths: Partial<Record<HehIconName, string>> = {
  bag: "M5.4 8h13.2l1.2 11.6a1.7 1.7 0 0 1-1.7 1.9H5.9a1.7 1.7 0 0 1-1.7-1.9L5.4 8Zm3.4 0V6a3.2 3.2 0 0 1 6.4 0v2",
  mic: "M12 3.2a2.9 2.9 0 0 0-2.9 2.9v5.4a2.9 2.9 0 1 0 5.8 0V6.1A2.9 2.9 0 0 0 12 3.2Zm-5.6 7.9v.5a5.6 5.6 0 0 0 11.2 0v-.5M12 17.2v3.3m-3 0h6",
  keyboard:
    "M6 9h.01M9.5 9h.01M13 9h.01M16.5 9h.01M6 12.2h.01M9.5 12.2h.01M13 12.2h.01M16.5 12.2h.01M8 15.5h8",
  wave: "M3.5 10.5v3m3.4-5.8v8.6m3.4-11.3v14m3.4-12.5v11m3.4-8.7v6.4m3.4-4.2v2",
  close: "m7.5 7.5 9 9m0-9-9 9",
  back: "m14.5 6.5-5.5 5.5 5.5 5.5",
  next: "m9.5 6.5 5.5 5.5-5.5 5.5",
  external: "M14 4h6v6m0-6-8.5 8.5M10 6H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4",
  clock: "M12 7.5V12l3 1.8",
  settings: "M4 6.5h6.5m4.5 0H20M4 12h3m4.5 0H20M4 17.5h10m4.5 0H20",
  info: "M12 11.2v5.3m0-8.7h.01",
  moon: "M19.8 14.1A8.2 8.2 0 0 1 9.9 4.2a8.2 8.2 0 1 0 9.9 9.9Z",
  globe: "M3.5 12h17M12 3.5c3.8 4.4 3.8 12.6 0 17-3.8-4.4-3.8-12.6 0-17Z",
  trash:
    "M4.5 6.5h15M9.5 6.5V4.3a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v2.2m-8 0 .9 12.2a1.6 1.6 0 0 0 1.6 1.5h6a1.6 1.6 0 0 0 1.6-1.5l.9-12.2M10 10.5v5.8m4-5.8v5.8",
  shirt:
    "m8.5 4 3.5 2 3.5-2 4.8 4.2-3 3.2-1.8-1.4v9.8a1 1 0 0 1-1 1H9.5a1 1 0 0 1-1-1V10l-1.8 1.4-3-3.2L8.5 4Z",
  coins:
    "M4.5 7.2c0 1.8 15 1.8 15 0s-15-1.8-15 0Zm0 0v4.6c0 2 15 2 15 0V7.2m-15 4.6v4.6c0 2 15 2 15 0v-4.6",
  tag: "M11.6 3.8H5.5A1.7 1.7 0 0 0 3.8 5.5v6.1a1.7 1.7 0 0 0 .5 1.2l6.9 6.9a1.7 1.7 0 0 0 2.4 0l6.1-6.1a1.7 1.7 0 0 0 0-2.4l-6.9-6.9a1.7 1.7 0 0 0-1.2-.5Z",
  ruler:
    "M4.5 9.2h15a1.5 1.5 0 0 1 1.5 1.5v2.6a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 13.3v-2.6a1.5 1.5 0 0 1 1.5-1.5Zm3.5 0v2.4m4-2.4v3.2m4-3.2v2.4",
  shoe: "M4 15.5h15.5a1.5 1.5 0 0 0 1.3-2.2c-.7-1.2-2.2-1.7-4.1-1.9l-3.4-4.1-2.1 1.4a3.2 3.2 0 0 1-3.9-.4L6 7.1 4 12.2v3.3Z",
  headphones:
    "M4.5 14v-2.2a7.5 7.5 0 0 1 15 0V14m-15 0a2.2 2.2 0 0 0 2.2 2.2h.6a1.5 1.5 0 0 0 1.5-1.5v-2.4a1.5 1.5 0 0 0-1.5-1.5h-.6A2.2 2.2 0 0 0 4.5 13v1Zm15 0a2.2 2.2 0 0 1-2.2 2.2h-.6a1.5 1.5 0 0 1-1.5-1.5v-2.4a1.5 1.5 0 0 1 1.5-1.5h.6a2.2 2.2 0 0 1 2.2 2.2v1Z",
  sparkles:
    "M12 4.2 13.6 9l4.8 1.6-4.8 1.6L12 17l-1.6-4.8L5.6 10.6 10.4 9 12 4.2Zm6.2 11.2.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z",
  arrowRight: "M5 12h14m-6-6 6 6-6 6",
};

export function HehIcon({
  name,
  size = 24,
  color = "#1A2238",
  strokeWidth = 1.5,
}: {
  readonly name: HehIconName;
  readonly size?: number;
  readonly color?: string;
  readonly strokeWidth?: number;
}) {
  return (
    <Svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={true}
    >
      {paths[name] ? <Path d={paths[name]} /> : null}
      {name === "keyboard" ? <Rect x={2.8} y={5} width={18.4} height={14} rx={3.5} /> : null}
      {name === "more"
        ? [4.8, 12, 19.2].map((cx) => (
            <Circle key={cx} cx={cx} cy={12} r={1.65} fill={color} strokeWidth={0} />
          ))
        : null}
      {name === "clock" || name === "info" || name === "globe" ? (
        <Circle cx={12} cy={12} r={8.5} />
      ) : null}
      {name === "tag" ? <Circle cx={8} cy={8} r={1.1} fill={color} strokeWidth={0} /> : null}
      {name === "settings" ? (
        <>
          <Circle cx={12.8} cy={6.5} r={1.8} />
          <Circle cx={9.2} cy={12} r={1.8} />
          <Circle cx={16.2} cy={17.5} r={1.8} />
        </>
      ) : null}
      {name === "stop" ? (
        <Rect x={6.5} y={6.5} width={11} height={11} rx={3} fill={color} strokeWidth={0} />
      ) : null}
    </Svg>
  );
}
