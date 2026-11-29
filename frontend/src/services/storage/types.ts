import type { SearchIntentV2Output } from "@/api";
import type { HomeInputMode } from "@/features/search/types";
import type { ThemeMode } from "@/theme";

export type HistoryRetentionLimit = 20 | 50 | 100;

export const RETENTION_LIMIT_OPTIONS: readonly HistoryRetentionLimit[] = [20, 50, 100];
export const HISTORY_RETENTION_DAYS = 30;
export const HISTORY_RETENTION_MS = HISTORY_RETENTION_DAYS * 24 * 60 * 60 * 1000;

export interface AppSettings {
  readonly themeMode: ThemeMode;
  readonly defaultInputMode: HomeInputMode;
  readonly historyEnabled: boolean;
  readonly historyRetentionLimit: HistoryRetentionLimit;
}

export const DEFAULT_APP_SETTINGS: AppSettings = {
  themeMode: "system",
  defaultInputMode: "voice",
  historyEnabled: true,
  historyRetentionLimit: 50,
};

/**
 * Saved search intent snapshot stored strictly on device.
 * Provider URLs are never persisted or trusted directly; replay always re-resolves via backend.
 */
export interface SearchHistoryEntry {
  readonly id: string;
  readonly rawQuery: string;
  readonly inputSource: "text" | "voice";
  readonly intent: SearchIntentV2Output;
  readonly summaryText: string;
  readonly appliedCount: number;
  readonly mappingVersion: string;
  readonly createdAt: number;
}

export interface SaveHistoryEntryInput {
  readonly id: string;
  readonly rawQuery: string;
  readonly inputSource: "text" | "voice";
  readonly intent: SearchIntentV2Output;
  readonly summaryText: string;
  readonly appliedCount: number;
  readonly mappingVersion: string;
  readonly createdAt?: number;
}

export interface LocalStorageRepository {
  initialize(): Promise<void>;
  getSettings(): Promise<AppSettings>;
  updateSettings(patch: Partial<AppSettings>): Promise<AppSettings>;
  listHistory(): Promise<readonly SearchHistoryEntry[]>;
  getHistoryEntry(id: string): Promise<SearchHistoryEntry | null>;
  saveHistoryEntry(input: SaveHistoryEntryInput): Promise<SearchHistoryEntry | null>;
  deleteHistoryEntry(id: string): Promise<void>;
  clearHistory(): Promise<number>;
  close(): Promise<void>;
}

export function normalizeRetentionLimit(value: unknown): HistoryRetentionLimit {
  const num = Number(value);
  if (num === 20 || num === 50 || num === 100) {
    return num;
  }
  return DEFAULT_APP_SETTINGS.historyRetentionLimit;
}

export function normalizeThemeMode(value: unknown): ThemeMode {
  if (value === "system" || value === "light" || value === "dark") {
    return value;
  }
  return DEFAULT_APP_SETTINGS.themeMode;
}

export function normalizeDefaultInputMode(value: unknown): HomeInputMode {
  if (value === "voice" || value === "text") {
    return value;
  }
  return DEFAULT_APP_SETTINGS.defaultInputMode;
}
