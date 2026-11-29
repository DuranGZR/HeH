import { Platform } from "react-native";

export type SqlParam = string | number | null;

/** Minimal async SQLite interface shared by `expo-sqlite` native runtime and Node/unit test drivers. */
export interface SqlExecutor {
  execAsync(sql: string): Promise<void>;
  runAsync(sql: string, params?: readonly SqlParam[]): Promise<void>;
  getFirstAsync<T>(sql: string, params?: readonly SqlParam[]): Promise<T | null>;
  getAllAsync<T>(sql: string, params?: readonly SqlParam[]): Promise<readonly T[]>;
  closeAsync(): Promise<void>;
}

/**
 * Open the native `expo-sqlite` database (`heh_local.db`) with WAL journaling enabled.
 * Only intended for iOS/Android native builds; web uses `WebLocalRepository` without COOP/COEP headers.
 */
export async function openNativeSqliteExecutor(dbName = "heh_local.db"): Promise<SqlExecutor> {
  if (Platform.OS === "web") {
    throw new Error("Native SQLite driver is only used on iOS/Android native targets.");
  }
  // Load expo-sqlite lazily so web/jest renders without WASM worker headers do not fail at import time.
  const sqliteModule = await import("expo-sqlite");
  const db = await sqliteModule.openDatabaseAsync(dbName);
  await db.execAsync("PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;");

  return {
    execAsync: (sql) => db.execAsync(sql),
    runAsync: async (sql, params = []) => {
      await db.runAsync(sql, [...params]);
    },
    getFirstAsync: <T>(sql: string, params: readonly SqlParam[] = []) =>
      db.getFirstAsync<T>(sql, [...params]),
    getAllAsync: <T>(sql: string, params: readonly SqlParam[] = []) =>
      db.getAllAsync<T>(sql, [...params]),
    closeAsync: () => db.closeAsync(),
  };
}
