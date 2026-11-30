import type { SqlExecutor } from "./sqliteTypes";
export type { SqlExecutor, SqlParam } from "./sqliteTypes";

/** Keep native SQLite/WASM out of the web bundle; the web repository uses localStorage. */
export async function openNativeSqliteExecutor(dbName = "heh_local.db"): Promise<SqlExecutor> {
  throw new Error(`Native SQLite is unavailable on web: ${dbName}`);
}
