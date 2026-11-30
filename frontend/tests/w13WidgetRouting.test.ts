import { redirectSystemPath } from "../app/+native-intent";
import { buildWidgetSearchUri, parseWidgetDeepLink } from "../src/services/widgets/deepLink";
import {
  beginWidgetLaunch,
  finishWidgetLaunch,
  getWidgetLaunchMetrics,
} from "../src/services/widgets/launchMetrics";

const hostileLinks = [
  "heh://search?mode=voice&mode=text",
  "heh://search?mode=voice&%6dode=text",
  "heh://search?mode=voice&q=secret",
  "heh://search?mode=text&replayId=private-record",
  "heh://search?mode=text&widgetLaunch=1",
  "heh://search?mode=voice#",
  "heh://search?mode=voice#text",
  "heh://search?mode=voice%0a",
  "heh://search?mode=%76oice",
  "heh://search?mode=Voice",
  "heh://search?mode=record_hidden",
  "heh://search?mode=",
  "heh://search",
  "heh://evil@search?mode=voice",
  "heh://search:123?mode=voice",
  "heh://search:?mode=voice",
  "heh://search/../search?mode=voice",
  "heh://search/%2e%2e/search?mode=voice",
  "heh://search/?mode=voice",
  "heh:////search?mode=voice",
  "heh://settings?mode=voice",
  "https://search?mode=voice",
  "javascript:alert(1)",
  " heh://search?mode=voice",
  "heh://search?mode=voice\n",
  "heh://search?mode=voice\u0000",
  "heh://search\\?mode=voice",
  `heh://search?mode=${"x".repeat(300)}`,
];

it.each(hostileLinks)("blocks an external widget command: %s", (path) => {
  expect(parseWidgetDeepLink(path).destination).toBe("home");
  expect(redirectSystemPath({ path, initial: true })).toBe("/");
  expect(redirectSystemPath({ path, initial: false })).toBe("/");
});

it.each([true, false])("routes both modes on initial=%s and renews repeat taps", (initial) => {
  for (const mode of ["voice", "text"] as const) {
    const path = buildWidgetSearchUri(mode);
    const first = redirectSystemPath({ path, initial });
    const second = redirectSystemPath({ path, initial });
    expect(first).toMatch(new RegExp(`^/search\\?mode=${mode}&widgetLaunch=[1-9][0-9]*$`));
    expect(second).not.toBe(first);
    expect(redirectSystemPath({ path: `/search?mode=${mode}`, initial })).toContain(
      `mode=${mode}&widgetLaunch=`,
    );
    expect(redirectSystemPath({ path: `heh:///search?mode=${mode}`, initial })).toContain(
      `mode=${mode}&widgetLaunch=`,
    );
  }
});

it.each(["", "/", "heh://", "heh:///", "/history", "/search?mode=text&q=secret"])(
  "returns safely to home for %s",
  (path) => {
    expect(redirectSystemPath({ path, initial: true })).toBe("/");
  },
);

it("does not trust the mode type at an external construction boundary", () => {
  expect(() => buildWidgetSearchUri("record" as "voice")).toThrow("Invalid widget");
});

it("keeps only bounded, sanitized JS launch samples and ignores stale/repeated completion", () => {
  const old = beginWidgetLaunch("voice", true, 100);
  const current = beginWidgetLaunch("text", false, 200);
  finishWidgetLaunch(old, 250);
  finishWidgetLaunch(current, 260);
  finishWidgetLaunch(current, 300);
  expect(getWidgetLaunchMetrics().samples.at(-1)).toEqual({
    mode: "text",
    initial: false,
    durationMs: 60,
  });
  for (let i = 0; i < 40; i++) finishWidgetLaunch(beginWidgetLaunch("voice", true, i), i + 10);
  const metrics = getWidgetLaunchMetrics();
  expect(metrics.scope).toBe("js_intent_to_screen_commit");
  expect(metrics.samples).toHaveLength(32);
  expect(
    metrics.samples.every(
      (sample) => Object.keys(sample).sort().join() === "durationMs,initial,mode",
    ),
  ).toBe(true);
  const count = metrics.samples.length;
  finishWidgetLaunch(beginWidgetLaunch("text", false, 10), 9);
  finishWidgetLaunch(beginWidgetLaunch("text", false, 10), Number.NaN);
  expect(getWidgetLaunchMetrics().samples).toHaveLength(count);
});
