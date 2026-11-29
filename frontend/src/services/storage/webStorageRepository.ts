import {
  DEFAULT_APP_SETTINGS,
  HISTORY_RETENTION_MS,
  normalizeDefaultInputMode,
  normalizeRetentionLimit,
  normalizeThemeMode,
  type AppSettings,
  type LocalStorageRepository,
  type SaveHistoryEntryInput,
  type SearchHistoryEntry,
} from "./types";

const WEB_STORE_KEY = "heh_local_store_v1";

interface SerializedWebStore {
  readonly settings: AppSettings;
  readonly history: readonly SearchHistoryEntry[];
}

function readWebStorage(): SerializedWebStore {
  const empty: SerializedWebStore = { settings: DEFAULT_APP_SETTINGS, history: [] };
  try {
    if (typeof globalThis.localStorage === "undefined") {
      return empty;
    }
    const raw = globalThis.localStorage.getItem(WEB_STORE_KEY);
    if (!raw) {
      return empty;
    }
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return empty;
    }
    const obj = parsed as Partial<SerializedWebStore>;
    const rawSettings = (obj.settings ?? {}) as Partial<AppSettings>;
    const settings: AppSettings = {
      themeMode: normalizeThemeMode(rawSettings.themeMode),
      defaultInputMode: normalizeDefaultInputMode(rawSettings.defaultInputMode),
      historyEnabled:
        typeof rawSettings.historyEnabled === "boolean"
          ? rawSettings.historyEnabled
          : DEFAULT_APP_SETTINGS.historyEnabled,
      historyRetentionLimit: normalizeRetentionLimit(rawSettings.historyRetentionLimit),
    };
    const history = Array.isArray(obj.history)
      ? obj.history.filter(
          (item): item is SearchHistoryEntry =>
            Boolean(item) &&
            typeof item === "object" &&
            typeof item.id === "string" &&
            typeof item.rawQuery === "string" &&
            typeof item.mappingVersion === "string" &&
            Boolean(item.intent) &&
            typeof item.createdAt === "number",
        )
      : [];
    return {
      settings,
      history: history
        .slice()
        .sort((a, b) => b.createdAt - a.createdAt)
        .slice(0, settings.historyRetentionLimit),
    };
  } catch {
    throw new Error("Yerel geçmiş okunamadı.");
  }
}

function writeWebStorage(state: SerializedWebStore): void {
  if (typeof globalThis.localStorage !== "undefined") {
    globalThis.localStorage.setItem(WEB_STORE_KEY, JSON.stringify(state));
  }
}

/**
 * Web/SSR fallback implementing `LocalStorageRepository` via `localStorage` + in-memory cache.
 * Keeps standard browser previews working without requiring COOP/COEP SharedArrayBuffer headers.
 */
export class WebLocalRepository implements LocalStorageRepository {
  private cache: SerializedWebStore | null = null;

  constructor(private readonly persistent = true) {}

  async initialize(): Promise<void> {
    if (!this.cache) {
      const stored = this.persistent
        ? readWebStorage()
        : { settings: DEFAULT_APP_SETTINGS, history: [] };
      const history = stored.history.filter(
        (entry) => entry.createdAt > Date.now() - HISTORY_RETENTION_MS,
      );
      const next = { settings: stored.settings, history };
      if (this.persistent && history.length !== stored.history.length) writeWebStorage(next);
      this.cache = next;
    }
  }

  private async ensureState(): Promise<SerializedWebStore> {
    await this.initialize();
    const state = this.cache ?? { settings: DEFAULT_APP_SETTINGS, history: [] };
    const history = state.history.filter(
      (entry) => entry.createdAt > Date.now() - HISTORY_RETENTION_MS,
    );
    if (history.length !== state.history.length) {
      const next = { settings: state.settings, history };
      if (this.persistent) writeWebStorage(next);
      this.cache = next;
      return next;
    }
    return state;
  }

  async getSettings(): Promise<AppSettings> {
    const state = await this.ensureState();
    return state.settings;
  }

  async updateSettings(patch: Partial<AppSettings>): Promise<AppSettings> {
    const state = await this.ensureState();
    const nextSettings: AppSettings = {
      themeMode:
        patch.themeMode !== undefined
          ? normalizeThemeMode(patch.themeMode)
          : state.settings.themeMode,
      defaultInputMode:
        patch.defaultInputMode !== undefined
          ? normalizeDefaultInputMode(patch.defaultInputMode)
          : state.settings.defaultInputMode,
      historyEnabled:
        patch.historyEnabled !== undefined
          ? Boolean(patch.historyEnabled)
          : state.settings.historyEnabled,
      historyRetentionLimit:
        patch.historyRetentionLimit !== undefined
          ? normalizeRetentionLimit(patch.historyRetentionLimit)
          : state.settings.historyRetentionLimit,
    };
    const nextHistory = state.history.slice(0, nextSettings.historyRetentionLimit);
    const next = { settings: nextSettings, history: nextHistory };
    if (this.persistent) writeWebStorage(next);
    this.cache = next;
    return nextSettings;
  }

  async listHistory(): Promise<readonly SearchHistoryEntry[]> {
    const state = await this.ensureState();
    return state.history;
  }

  async getHistoryEntry(id: string): Promise<SearchHistoryEntry | null> {
    const state = await this.ensureState();
    return state.history.find((item) => item.id === id) ?? null;
  }

  async saveHistoryEntry(input: SaveHistoryEntryInput): Promise<SearchHistoryEntry | null> {
    const state = await this.ensureState();
    if (!state.settings.historyEnabled) {
      return null;
    }
    const trimmed = input.rawQuery.trim();
    if (!trimmed) {
      return null;
    }
    const createdAt = input.createdAt ?? Date.now();
    if (createdAt <= Date.now() - HISTORY_RETENTION_MS) return null;
    const entry: SearchHistoryEntry = {
      id: input.id,
      rawQuery: trimmed,
      inputSource: input.inputSource,
      intent: input.intent,
      summaryText: input.summaryText,
      appliedCount: Math.max(0, input.appliedCount),
      mappingVersion: input.mappingVersion,
      createdAt,
    };
    const merged = [entry, ...state.history.filter((item) => item.id !== entry.id)]
      .sort((a, b) => b.createdAt - a.createdAt)
      .slice(0, state.settings.historyRetentionLimit);
    const next = { settings: state.settings, history: merged };
    if (this.persistent) writeWebStorage(next);
    this.cache = next;
    return entry;
  }

  async deleteHistoryEntry(id: string): Promise<void> {
    const state = await this.ensureState();
    const next = {
      settings: state.settings,
      history: state.history.filter((item) => item.id !== id),
    };
    if (this.persistent) writeWebStorage(next);
    this.cache = next;
  }

  async clearHistory(): Promise<number> {
    const state = await this.ensureState();
    const removed = state.history.length;
    const next = { settings: state.settings, history: [] };
    if (this.persistent) writeWebStorage(next);
    this.cache = next;
    return removed;
  }

  async close(): Promise<void> {
    this.cache = null;
  }
}
