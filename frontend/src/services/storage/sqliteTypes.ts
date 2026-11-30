export type SqlParam = string | number | null;

/** Shared contract for native SQLite and the test driver. */
export interface SqlExecutor {
  execAsync(sql: string): Promise<void>;
  runAsync(sql: string, params?: readonly SqlParam[]): Promise<void>;
  getFirstAsync<T>(sql: string, params?: readonly SqlParam[]): Promise<T | null>;
  getAllAsync<T>(sql: string, params?: readonly SqlParam[]): Promise<readonly T[]>;
  closeAsync(): Promise<void>;
}
