import type { SearchIntentV2Output } from "@/api";

import { isHistoryIntent } from "./historySnapshot";
import { migrateSqliteDatabase } from "./migrations";
import type { SqlExecutor } from "./sqliteDriver";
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

interface SettingRow {
  readonly key: string;
  readonly value: string;
}

interface HistoryRow {
  readonly id: string;
  readonly raw_query: string;
  readonly input_source: string;
  readonly intent_json: string;
  readonly summary_text: string;
  readonly applied_count: number;
  readonly mapping_version: string;
  readonly created_at: number;
}

const SETTING_KEYS = {
  themeMode: "theme_mode",
  defaultInputMode: "default_input_mode",
  historyEnabled: "history_enabled",
  historyRetentionLimit: "history_retention_limit",
} as const;

function parseIntentSnapshot(rawJson: string): SearchIntentV2Output | null {
  try {
    const parsed: unknown = JSON.parse(rawJson);
    return isHistoryIntent(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function rowToHistoryEntry(row: HistoryRow): SearchHistoryEntry | null {
  const intent = parseIntentSnapshot(row.intent_json);
  if (!intent) {
    return null;
  }
  return {
    id: row.id,
    rawQuery: row.raw_query,
    inputSource: row.input_source === "voice" ? "voice" : "text",
    intent,
    summaryText: row.summary_text,
    appliedCount: Math.max(0, Number(row.applied_count) || 0),
    mappingVersion: row.mapping_version,
    createdAt: Number(row.created_at) || 0,
  };
}

/**
 * Local SQLite repository persisting user preferences and bounded offline search history.
 */
export class SqliteLocalRepository implements LocalStorageRepository {
  private readonly db: SqlExecutor;
  private initialized = false;
  private initPromise: Promise<void> | null = null;
  private writeQueue: Promise<void> = Promise.resolve();

  constructor(db: SqlExecutor) {
    this.db = db;
  }

  async initialize(): Promise<void> {
    if (this.initialized) {
      return;
    }
    if (!this.initPromise) {
      this.initPromise = migrateSqliteDatabase(this.db)
        .then(async () => {
          await this.pruneExpiredHistory();
          this.initialized = true;
        })
        .catch((error: unknown) => {
          this.initPromise = null;
          throw error;
        });
    }
    return this.initPromise;
  }

  async getSettings(): Promise<AppSettings> {
    await this.initialize();
    const rows = await this.db.getAllAsync<SettingRow>("SELECT key, value FROM app_settings;");
    const map = new Map(rows.map((row) => [row.key, row.value]));

    const historyEnabledRaw = map.get(SETTING_KEYS.historyEnabled);
    return {
      themeMode: normalizeThemeMode(map.get(SETTING_KEYS.themeMode)),
      defaultInputMode: normalizeDefaultInputMode(map.get(SETTING_KEYS.defaultInputMode)),
      historyEnabled:
        historyEnabledRaw === undefined
          ? DEFAULT_APP_SETTINGS.historyEnabled
          : historyEnabledRaw === "1",
      historyRetentionLimit: normalizeRetentionLimit(map.get(SETTING_KEYS.historyRetentionLimit)),
    };
  }

  private write<T>(operation: () => Promise<T>): Promise<T> {
    const pending = this.writeQueue.then(async () => {
      await this.initialize();
      await this.db.execAsync("BEGIN IMMEDIATE;");
      try {
        const result = await operation();
        await this.db.execAsync("COMMIT;");
        return result;
      } catch (error) {
        await this.db.execAsync("ROLLBACK;").catch(() => {});
        throw error;
      }
    });
    this.writeQueue = pending.then(
      () => {},
      () => {},
    );
    return pending;
  }

  updateSettings(patch: Partial<AppSettings>): Promise<AppSettings> {
    return this.write(() => this.persistSettings(patch));
  }

  private async persistSettings(patch: Partial<AppSettings>): Promise<AppSettings> {
    await this.initialize();
    const current = await this.getSettings();
    const next: AppSettings = {
      themeMode:
        patch.themeMode !== undefined ? normalizeThemeMode(patch.themeMode) : current.themeMode,
      defaultInputMode:
        patch.defaultInputMode !== undefined
          ? normalizeDefaultInputMode(patch.defaultInputMode)
          : current.defaultInputMode,
      historyEnabled:
        patch.historyEnabled !== undefined ? Boolean(patch.historyEnabled) : current.historyEnabled,
      historyRetentionLimit:
        patch.historyRetentionLimit !== undefined
          ? normalizeRetentionLimit(patch.historyRetentionLimit)
          : current.historyRetentionLimit,
    };

    const now = Date.now();
    const pairs: readonly [string, string][] = [
      [SETTING_KEYS.themeMode, next.themeMode],
      [SETTING_KEYS.defaultInputMode, next.defaultInputMode],
      [SETTING_KEYS.historyEnabled, next.historyEnabled ? "1" : "0"],
      [SETTING_KEYS.historyRetentionLimit, String(next.historyRetentionLimit)],
    ];
    for (const [key, value] of pairs) {
      await this.db.runAsync(
        `INSERT INTO app_settings (key, value, updated_at)
         VALUES (?, ?, ?)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;`,
        [key, value, now],
      );
    }

    await this.pruneExcessHistory(next.historyRetentionLimit);
    return next;
  }

  async listHistory(): Promise<readonly SearchHistoryEntry[]> {
    await this.initialize();
    await this.pruneExpiredHistory();
    const rows = await this.db.getAllAsync<HistoryRow>(
      `SELECT id, raw_query, input_source, intent_json, summary_text, applied_count, mapping_version, created_at
       FROM search_history
       ORDER BY created_at DESC, rowid DESC;`,
    );
    return rows.map(rowToHistoryEntry).filter((item): item is SearchHistoryEntry => item !== null);
  }

  async getHistoryEntry(id: string): Promise<SearchHistoryEntry | null> {
    await this.initialize();
    await this.pruneExpiredHistory();
    const row = await this.db.getFirstAsync<HistoryRow>(
      `SELECT id, raw_query, input_source, intent_json, summary_text, applied_count, mapping_version, created_at
       FROM search_history
       WHERE id = ?;`,
      [id],
    );
    return row ? rowToHistoryEntry(row) : null;
  }

  saveHistoryEntry(input: SaveHistoryEntryInput): Promise<SearchHistoryEntry | null> {
    return this.write(() => this.persistHistoryEntry(input));
  }

  private async persistHistoryEntry(
    input: SaveHistoryEntryInput,
  ): Promise<SearchHistoryEntry | null> {
    await this.initialize();
    const settings = await this.getSettings();
    if (!settings.historyEnabled) {
      return null;
    }

    const trimmedQuery = input.rawQuery.trim();
    if (!trimmedQuery) {
      return null;
    }

    const createdAt = input.createdAt ?? Date.now();
    if (createdAt <= Date.now() - HISTORY_RETENTION_MS) {
      return null;
    }
    const entry: SearchHistoryEntry = {
      id: input.id,
      rawQuery: trimmedQuery,
      inputSource: input.inputSource,
      intent: input.intent,
      summaryText: input.summaryText,
      appliedCount: Math.max(0, input.appliedCount),
      mappingVersion: input.mappingVersion,
      createdAt,
    };

    await this.db.runAsync(
      `INSERT INTO search_history (
         id, raw_query, input_source, intent_json, summary_text, applied_count, mapping_version, created_at
       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(id) DO UPDATE SET
         raw_query = excluded.raw_query,
         input_source = excluded.input_source,
         intent_json = excluded.intent_json,
         summary_text = excluded.summary_text,
         applied_count = excluded.applied_count,
         mapping_version = excluded.mapping_version,
         created_at = excluded.created_at;`,
      [
        entry.id,
        entry.rawQuery,
        entry.inputSource,
        JSON.stringify(entry.intent),
        entry.summaryText,
        entry.appliedCount,
        entry.mappingVersion,
        entry.createdAt,
      ],
    );

    await this.pruneExcessHistory(settings.historyRetentionLimit);
    return entry;
  }

  deleteHistoryEntry(id: string): Promise<void> {
    return this.write(() => this.deleteEntry(id));
  }

  private async deleteEntry(id: string): Promise<void> {
    await this.initialize();
    await this.db.runAsync("DELETE FROM search_history WHERE id = ?;", [id]);
  }

  clearHistory(): Promise<number> {
    return this.write(() => this.deleteAllEntries());
  }

  private async deleteAllEntries(): Promise<number> {
    await this.initialize();
    const countRow = await this.db.getFirstAsync<{ readonly total: number }>(
      "SELECT COUNT(*) AS total FROM search_history;",
    );
    const total = Number(countRow?.total ?? 0);
    if (total > 0) {
      await this.db.runAsync("DELETE FROM search_history;");
    }
    return total;
  }

  async close(): Promise<void> {
    await this.writeQueue;
    await this.db.closeAsync();
    this.initialized = false;
    this.initPromise = null;
  }

  private async pruneExcessHistory(limit: number): Promise<void> {
    await this.pruneExpiredHistory();
    await this.db.runAsync(
      `DELETE FROM search_history
       WHERE id NOT IN (
         SELECT id FROM search_history
         ORDER BY created_at DESC, rowid DESC
         LIMIT ?
       );`,
      [limit],
    );
  }

  private async pruneExpiredHistory(): Promise<void> {
    await this.db.runAsync("DELETE FROM search_history WHERE created_at <= ?;", [
      Date.now() - HISTORY_RETENTION_MS,
    ]);
  }
}
