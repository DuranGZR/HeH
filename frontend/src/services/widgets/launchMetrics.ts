import type { SearchInputMode } from "./deepLink";

interface LaunchSample {
  readonly mode: SearchInputMode;
  readonly initial: boolean;
  readonly durationMs: number;
}

let sequence = 0;
let pending: { id: string; startedAt: number; mode: SearchInputMode; initial: boolean } | undefined;
const samples: LaunchSample[] = [];

/** JS native-intent receipt to committed search screen; excludes OS process/extension launch. */
export function beginWidgetLaunch(
  mode: SearchInputMode,
  initial: boolean,
  now = performance.now(),
) {
  const id = String(++sequence);
  pending = { id, startedAt: now, mode, initial };
  return id;
}

export function finishWidgetLaunch(id: string, now = performance.now()): void {
  if (!pending || pending.id !== id) return;
  const { startedAt, mode, initial } = pending;
  pending = undefined;
  const durationMs = now - startedAt;
  if (!Number.isFinite(durationMs) || durationMs < 0) return;
  samples.push({ mode, initial, durationMs });
  if (samples.length > 32) samples.shift();
}

/** Bounded process-memory diagnostics: no URI, query, transcript, history or persistent ID. */
export function getWidgetLaunchMetrics() {
  return {
    scope: "js_intent_to_screen_commit" as const,
    capacity: 32,
    samples: samples.map((sample) => ({ ...sample })),
  };
}
