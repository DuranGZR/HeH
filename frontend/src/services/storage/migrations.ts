import type { SqlExecutor } from "./sqliteDriver";

export const LATEST_SQLITE_SCHEMA_VERSION = 1;

const MIGRATION_V1_SQL = `
CREATE TABLE IF NOT EXISTS app_settings (
  key TEXT PRIMARY KEY NOT NULL,
  value TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS search_history (
  id TEXT PRIMARY KEY NOT NULL,
  raw_query TEXT NOT NULL,
  input_source TEXT NOT NULL CHECK (input_source IN ('text', 'voice')),
  intent_json TEXT NOT NULL,
  summary_text TEXT NOT NULL,
  applied_count INTEGER NOT NULL DEFAULT 0,
  mapping_version TEXT NOT NULL,
  created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_search_history_created_at
  ON search_history (created_at DESC);

PRAGMA user_version = 1;
`;

/**
 * Apply sequential, idempotent SQLite schema migrations via `PRAGMA user_version`.
 */
export async function migrateSqliteDatabase(db: SqlExecutor): Promise<number> {
  const versionRow = await db.getFirstAsync<{ readonly user_version: number }>(
    "PRAGMA user_version;",
  );
  const currentVersion = Number(versionRow?.user_version ?? 0);
  if (currentVersion > LATEST_SQLITE_SCHEMA_VERSION) {
    throw new Error("Local database schema is newer than this app; refusing to modify it.");
  }

  if (currentVersion < 1) {
    await db.execAsync(MIGRATION_V1_SQL);
    return 1;
  }
  return currentVersion;
}
