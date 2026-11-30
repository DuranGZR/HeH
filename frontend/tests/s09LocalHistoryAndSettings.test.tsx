import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import React from "react";

import HomeScreen from "../app/index";
import {
  HehApiClient,
  createHehQueryClient,
  type FetchLike,
  type SearchIntentV2Output,
} from "../src/api";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import { useSearchFlow } from "../src/features/search/queryHooks";
import {
  LATEST_SQLITE_SCHEMA_VERSION,
  HISTORY_RETENTION_MS,
  LocalStoreProvider,
  SqliteLocalRepository,
  WebLocalRepository,
  useLocalStore,
  type SearchHistoryEntry,
  type SqlExecutor,
  type SqlParam,
} from "../src/services/storage";
import { HehThemeProvider } from "../src/theme";

const mockPush = jest.fn();

jest.mock("expo-router", () => ({
  useIsFocused: () => true,
  useRouter: () => ({
    push: mockPush,
    replace: jest.fn(),
    back: jest.fn(),
    canGoBack: () => false,
  }),
  useLocalSearchParams: () => ({}),
}));

interface BackingHistoryRow {
  readonly rowid: number;
  readonly id: string;
  readonly raw_query: string;
  readonly input_source: string;
  readonly intent_json: string;
  readonly summary_text: string;
  readonly applied_count: number;
  readonly mapping_version: string;
  readonly created_at: number;
}

interface InMemoryDiskDatabase {
  userVersion: number;
  nextRowId: number;
  readonly executedSql: string[];
  readonly settings: Map<string, { readonly value: string; readonly updated_at: number }>;
  readonly history: Map<string, BackingHistoryRow>;
}

function createBackingDb(): InMemoryDiskDatabase {
  return {
    userVersion: 0,
    nextRowId: 1,
    executedSql: [],
    settings: new Map(),
    history: new Map(),
  };
}

/**
 * Deterministic SQLite `SqlExecutor` test double backed by persistent in-memory tables,
 * verifying schema versioning (`PRAGMA user_version`), parameterized writes, and reopen survival.
 */
function createFakeSqliteExecutor(backing: InMemoryDiskDatabase): SqlExecutor {
  const sortedHistory = (): BackingHistoryRow[] =>
    Array.from(backing.history.values()).sort(
      (a, b) => b.created_at - a.created_at || b.rowid - a.rowid,
    );

  return {
    async execAsync(sql: string): Promise<void> {
      backing.executedSql.push(sql);
      const match = /PRAGMA\s+user_version\s*=\s*(\d+)/i.exec(sql);
      if (match) {
        backing.userVersion = Number(match[1]);
      }
    },
    async runAsync(sql: string, params: readonly SqlParam[] = []): Promise<void> {
      const normalized = sql.replace(/\s+/g, " ").trim().toUpperCase();
      if (normalized.startsWith("INSERT INTO APP_SETTINGS")) {
        const key = String(params[0] ?? "");
        const value = String(params[1] ?? "");
        const updated_at = Number(params[2] ?? 0);
        backing.settings.set(key, { value, updated_at });
        return;
      }
      if (normalized.startsWith("INSERT INTO SEARCH_HISTORY")) {
        const id = String(params[0] ?? "");
        const existing = backing.history.get(id);
        backing.history.set(id, {
          rowid: existing?.rowid ?? backing.nextRowId++,
          id,
          raw_query: String(params[1] ?? ""),
          input_source: String(params[2] ?? "text"),
          intent_json: String(params[3] ?? "{}"),
          summary_text: String(params[4] ?? ""),
          applied_count: Number(params[5] ?? 0),
          mapping_version: String(params[6] ?? ""),
          created_at: Number(params[7] ?? 0),
        });
        return;
      }
      if (normalized.startsWith("DELETE FROM SEARCH_HISTORY WHERE ID = ?")) {
        backing.history.delete(String(params[0] ?? ""));
        return;
      }
      if (normalized.startsWith("DELETE FROM SEARCH_HISTORY WHERE CREATED_AT <= ?")) {
        for (const [id, row] of backing.history) {
          if (row.created_at <= Number(params[0])) backing.history.delete(id);
        }
        return;
      }
      if (normalized.startsWith("DELETE FROM SEARCH_HISTORY WHERE ID NOT IN")) {
        const limit = Math.max(0, Number(params[0] ?? 0));
        const kept = sortedHistory()
          .slice(0, limit)
          .map((row) => row.id);
        const keepSet = new Set(kept);
        for (const id of backing.history.keys()) {
          if (!keepSet.has(id)) {
            backing.history.delete(id);
          }
        }
        return;
      }
      if (normalized === "DELETE FROM SEARCH_HISTORY;") {
        backing.history.clear();
      }
    },
    async getFirstAsync<T>(sql: string, params: readonly SqlParam[] = []): Promise<T | null> {
      const normalized = sql.replace(/\s+/g, " ").trim().toUpperCase();
      if (normalized === "PRAGMA USER_VERSION;") {
        return { user_version: backing.userVersion } as unknown as T;
      }
      if (normalized.includes("FROM SEARCH_HISTORY WHERE ID = ?")) {
        const row = backing.history.get(String(params[0] ?? ""));
        return (row as unknown as T) ?? null;
      }
      if (normalized.includes("SELECT COUNT(*) AS TOTAL FROM SEARCH_HISTORY")) {
        return { total: backing.history.size } as unknown as T;
      }
      return null;
    },
    async getAllAsync<T>(sql: string): Promise<readonly T[]> {
      const normalized = sql.replace(/\s+/g, " ").trim().toUpperCase();
      if (normalized.includes("FROM APP_SETTINGS")) {
        const out = Array.from(backing.settings.entries()).map(([key, item]) => ({
          key,
          value: item.value,
        }));
        return out as unknown as readonly T[];
      }
      if (normalized.includes("FROM SEARCH_HISTORY")) {
        return sortedHistory() as unknown as readonly T[];
      }
      return [];
    },
    async closeAsync(): Promise<void> {},
  };
}

function buildSampleIntent(rawQuery: string): SearchIntentV2Output {
  return {
    schema_version: "2.0.0",
    ontology_version: "1.1.0",
    span_coordinate_space: "normalized_query",
    intent_type: "product_search",
    raw_query: rawQuery,
    normalized_query: rawQuery.toLowerCase(),
    locale: "tr-TR",
    input_source: "text",
    category_key: "erkek_mont",
    criteria: [
      {
        id: "cat-1",
        field: "category",
        operator: "eq",
        value: "erkek_mont",
        display_label: "Erkek Mont",
        required: true,
        modality: "must",
        unit: null,
        source_span: "erkek mont",
        span_start: 0,
        span_end: 10,
        confidence: 1,
      },
    ],
    logic_groups: [{ operator: "all_of", criterion_ids: ["cat-1"] }],
  };
}

describe("S09 local SQLite storage, settings persistence, opt-out, and live replay", () => {
  it("keeps both settings when preference changes arrive together", async () => {
    const repos = [
      new WebLocalRepository(false),
      new SqliteLocalRepository(createFakeSqliteExecutor(createBackingDb())),
    ];
    for (const repo of repos) {
      await Promise.all([
        repo.updateSettings({ themeMode: "dark" }),
        repo.updateSettings({ historyEnabled: false }),
      ]);
      expect(await repo.getSettings()).toMatchObject({ themeMode: "dark", historyEnabled: false });
      await repo.close();
    }
  });

  it("waits for the existing repository initialization before changing settings", async () => {
    const repo = new WebLocalRepository(false);
    let releaseInitialization!: () => void;
    const ready = new Promise<void>((resolve) => {
      releaseInitialization = resolve;
    });
    const initialize = jest.spyOn(repo, "initialize").mockImplementation(() => ready);
    let store!: ReturnType<typeof useLocalStore>;
    function StoreHarness() {
      store = useLocalStore();
      return null;
    }
    await render(
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={repo}>
          <StoreHarness />
        </LocalStoreProvider>
      </HehThemeProvider>,
    );
    let saved: Promise<unknown>;
    await act(async () => {
      saved = store.updateSettings({ themeMode: "dark" });
    });
    expect(store.isReady).toBe(false);
    expect(initialize).toHaveBeenCalledTimes(1);
    await act(async () => {
      releaseInitialization();
      await saved;
    });
    expect(store.settings.themeMode).toBe("dark");
    expect(store.isReady).toBe(true);
  });

  it("finishes an in-flight save before clearing history", async () => {
    const repo = new SqliteLocalRepository(createFakeSqliteExecutor(createBackingDb()));
    const save = repo.saveHistoryEntry({
      id: "queued",
      rawQuery: "mont",
      inputSource: "text",
      intent: buildSampleIntent("mont"),
      summaryText: "",
      appliedCount: 0,
      mappingVersion: "v1",
    });
    const clear = repo.clearHistory();
    await Promise.all([save, clear]);
    expect(await repo.listHistory()).toEqual([]);
    await repo.close();
  });

  it("does not modify a database created by a newer app version", async () => {
    const backing = createBackingDb();
    backing.userVersion = LATEST_SQLITE_SCHEMA_VERSION + 1;
    const repo = new SqliteLocalRepository(createFakeSqliteExecutor(backing));
    await expect(repo.initialize()).rejects.toThrow(/newer/);
    expect(backing.executedSql).toEqual([]);
    expect(backing.userVersion).toBe(LATEST_SQLITE_SCHEMA_VERSION + 1);
    await repo.close();
  });
  beforeEach(() => {
    jest.spyOn(Date, "now").mockReturnValue(1_700_000_100_000);
  });
  afterEach(() => jest.restoreAllMocks());
  it("runs SQLite migrations cleanly, persists settings/history across reopen, and prunes limits", async () => {
    const backing = createBackingDb();
    const exec1 = createFakeSqliteExecutor(backing);
    const repo1 = new SqliteLocalRepository(exec1);
    await repo1.initialize();

    expect(backing.userVersion).toBe(LATEST_SQLITE_SCHEMA_VERSION);
    expect(
      backing.executedSql.some((s) => s.includes("CREATE TABLE IF NOT EXISTS search_history")),
    ).toBe(true);

    await repo1.updateSettings({
      themeMode: "dark",
      defaultInputMode: "text",
      historyRetentionLimit: 20,
    });

    for (let i = 1; i <= 25; i += 1) {
      const q = `siyah erkek mont ${i}`;
      await repo1.saveHistoryEntry({
        id: `hist-${i}`,
        rawQuery: q,
        inputSource: i % 2 === 0 ? "voice" : "text",
        intent: buildSampleIntent(q),
        summaryText: "1 web filtresi",
        appliedCount: 1,
        mappingVersion: "v1.0.0",
        createdAt: 1_700_000_000_000 + i * 1000,
      });
    }

    const beforeClose = await repo1.listHistory();
    expect(beforeClose).toHaveLength(20);
    expect(beforeClose[0]?.id).toBe("hist-25");
    expect(beforeClose[19]?.id).toBe("hist-6");
    await repo1.close();

    // Open a brand-new repository instance against the same persisted backing (cold restart simulation)
    const exec2 = createFakeSqliteExecutor(backing);
    const repo2 = new SqliteLocalRepository(exec2);
    await repo2.initialize();

    expect(backing.executedSql.filter((sql) => sql.includes("CREATE TABLE"))).toHaveLength(1);
    const reopenedSettings = await repo2.getSettings();
    expect(reopenedSettings).toEqual({
      themeMode: "dark",
      defaultInputMode: "text",
      historyEnabled: true,
      historyRetentionLimit: 20,
    });

    const offlineHistory = await repo2.listHistory();
    expect(offlineHistory).toHaveLength(20);
    expect(offlineHistory[0]?.rawQuery).toBe("siyah erkek mont 25");

    // Individual delete + opt-out guard check
    await repo2.deleteHistoryEntry("hist-25");
    expect(await repo2.getHistoryEntry("hist-25")).toBeNull();

    await repo2.updateSettings({ historyEnabled: false });
    const optOutWrite = await repo2.saveHistoryEntry({
      id: "hist-opt-out",
      rawQuery: "opt out testi",
      inputSource: "text",
      intent: buildSampleIntent("opt out testi"),
      summaryText: "0 web filtresi",
      appliedCount: 0,
      mappingVersion: "v1.0.0",
      createdAt: 1_800_000_000_000,
    });
    expect(optOutWrite).toBeNull();
    expect(await repo2.getHistoryEntry("hist-opt-out")).toBeNull();

    const clearedCount = await repo2.clearHistory();
    expect(clearedCount).toBe(19);
    expect(await repo2.listHistory()).toEqual([]);
    await repo2.close();
  });

  it("enforces opt-out, retention trimming, and clearAll in WebLocalRepository", async () => {
    const webRepo = new WebLocalRepository();
    await webRepo.initialize();

    await webRepo.updateSettings({ historyRetentionLimit: 50 });
    await webRepo.saveHistoryEntry({
      id: "w-1",
      rawQuery: "mavi laptop",
      inputSource: "text",
      intent: buildSampleIntent("mavi laptop"),
      summaryText: "1 web filtresi",
      appliedCount: 1,
      mappingVersion: "v1.0.0",
      createdAt: Date.now() - 2000,
    });
    expect(await webRepo.listHistory()).toHaveLength(1);

    await webRepo.updateSettings({ historyEnabled: false });
    const blocked = await webRepo.saveHistoryEntry({
      id: "w-2",
      rawQuery: "beyaz termos",
      inputSource: "voice",
      intent: buildSampleIntent("beyaz termos"),
      summaryText: "1 web filtresi",
      appliedCount: 1,
      mappingVersion: "v1.0.0",
      createdAt: Date.now() - 1000,
    });
    expect(blocked).toBeNull();
    expect(await webRepo.listHistory()).toHaveLength(1);
    await webRepo.clearHistory();
    expect(await webRepo.listHistory()).toHaveLength(0);
  });

  it("resolves saved edits against the current mapping without reparsing deleted criteria", async () => {
    const mockTransport = new MockSearchTransport();
    const resolveCalls: string[] = [];
    const parseCalls: string[] = [];
    let simulateMismatch = false;

    const fakeFetch: FetchLike = async (input, init) => {
      const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
      if (input.endsWith("/api/v1/search/resolve")) {
        resolveCalls.push(String(body.mapping_version ?? ""));
        if (simulateMismatch) {
          return new Response(
            JSON.stringify({
              error_code: "MAPPING_VERSION_MISMATCH",
              message: "Sözlük güncellendi",
              request_id: "req-409",
            }),
            { status: 409, headers: { "Content-Type": "application/json" } },
          );
        }
        const res = await mockTransport.resolveSearch(
          body as unknown as Parameters<typeof mockTransport.resolveSearch>[0],
        );
        return new Response(
          JSON.stringify({
            ...res,
            resolution: {
              ...res.resolution,
              url: "https://www.trendyol.com/sr?q=yeniden-cozuldu",
              mapping_version: "v2.0.0",
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json", "X-Request-ID": "r-1" } },
        );
      }
      if (input.endsWith("/api/v1/search/parse")) {
        parseCalls.push(String(body.text ?? ""));
        const parsed = await mockTransport.parseSearch(
          body as unknown as Parameters<typeof mockTransport.parseSearch>[0],
        );
        return new Response(JSON.stringify(parsed), {
          status: 200,
          headers: { "Content-Type": "application/json", "X-Request-ID": parsed.request_id },
        });
      }
      return new Response("Not Found", { status: 404 });
    };

    const client = new HehApiClient({ baseUrl: "http://localhost:8000", fetchImpl: fakeFetch });
    const queryClient = createHehQueryClient();
    const savedEntry: SearchHistoryEntry = {
      id: "hist-replay-1",
      rawQuery: "siyah erkek mont 3000 altı",
      inputSource: "text",
      intent: buildSampleIntent("siyah erkek mont 3000 altı"),
      summaryText: "1 web filtresi",
      appliedCount: 1,
      mappingVersion: "v1.0.0",
      createdAt: 1_700_000_000_000,
    };

    let flowApi!: ReturnType<typeof useSearchFlow>;
    function ReplayHarness() {
      flowApi = useSearchFlow({ transport: client, queryClient });
      return null;
    }

    await render(
      <QueryClientProvider client={queryClient}>
        <ReplayHarness />
      </QueryClientProvider>,
    );

    await act(async () => {
      await flowApi.replaySavedIntent(savedEntry);
    });
    expect(resolveCalls).toEqual([""]);
    expect(flowApi.resolution?.url).toBe("https://www.trendyol.com/sr?q=yeniden-cozuldu");
    expect(flowApi.resolution?.mapping_version).toBe("v2.0.0");
    expect(flowApi.intent?.criteria?.some((c) => c.field === "price" || c.field === "color")).toBe(
      false,
    );
    expect(parseCalls).toEqual([]);

    simulateMismatch = true;
    await act(async () => {
      await flowApi.replaySavedIntent(savedEntry);
    });
    expect(parseCalls).toEqual([]);
    expect(flowApi.phase).toBe("error");
    expect(flowApi.intent).toBeNull();
  });

  it("expires records at 30 days on SQLite and web reads, including after reopen", async () => {
    const now = Date.now();
    const backing = createBackingDb();
    const repositories = [
      new SqliteLocalRepository(createFakeSqliteExecutor(backing)),
      new WebLocalRepository(false),
    ];
    for (const repo of repositories) {
      await repo.saveHistoryEntry({
        id: "ttl",
        rawQuery: "mont",
        inputSource: "text",
        intent: buildSampleIntent("mont"),
        summaryText: "",
        appliedCount: 0,
        mappingVersion: "old",
        createdAt: now,
      });
      jest.spyOn(Date, "now").mockReturnValue(now + HISTORY_RETENTION_MS - 1);
      expect(await repo.getHistoryEntry("ttl")).not.toBeNull();
      jest.spyOn(Date, "now").mockReturnValue(now + HISTORY_RETENTION_MS);
      expect(await repo.getHistoryEntry("ttl")).toBeNull();
      expect(await repo.listHistory()).toEqual([]);
      jest.spyOn(Date, "now").mockReturnValue(now);
    }
    await repositories[0]?.close();
    const reopened = new SqliteLocalRepository(createFakeSqliteExecutor(backing));
    expect(await reopened.listHistory()).toEqual([]);
  });

  it("executes migrations, retention, opt-out, and deletes on the real SQLite engine", async () => {
    const { DatabaseSync } = jest.requireActual<{
      DatabaseSync: new (path: string) => {
        exec(sql: string): void;
        prepare(sql: string): {
          run(...params: SqlParam[]): unknown;
          get(...params: SqlParam[]): unknown;
          all(...params: SqlParam[]): unknown;
        };
        close(): void;
      };
    }>("node:sqlite");
    const database = new DatabaseSync(":memory:");
    const executor: SqlExecutor = {
      execAsync: async (sql) => {
        database.exec(sql);
      },
      runAsync: async (sql, params = []) => {
        database.prepare(sql).run(...params);
      },
      getFirstAsync: async <T,>(sql: string, params: readonly SqlParam[] = []) =>
        (database.prepare(sql).get(...params) as T | undefined) ?? null,
      getAllAsync: async <T,>(sql: string, params: readonly SqlParam[] = []) =>
        database.prepare(sql).all(...params) as T[],
      closeAsync: async () => {
        database.close();
      },
    };
    const repo = new SqliteLocalRepository(executor);
    try {
      await repo.initialize();
      await repo.updateSettings({ historyRetentionLimit: 20 });
      const beforeFailure = await repo.getSettings();
      const write = executor.runAsync;
      const failedWrite = jest
        .spyOn(executor, "runAsync")
        .mockImplementationOnce(write)
        .mockRejectedValueOnce(new Error("simulated disk failure"));
      await expect(
        repo.updateSettings({ themeMode: "dark", historyEnabled: false }),
      ).rejects.toThrow(/disk/);
      failedWrite.mockRestore();
      expect(await repo.getSettings()).toEqual(beforeFailure);
      for (let i = 0; i < 21; i++) {
        await repo.saveHistoryEntry({
          id: `real-${i}`,
          rawQuery: "mont",
          inputSource: "text",
          intent: buildSampleIntent("mont"),
          summaryText: "",
          appliedCount: 0,
          mappingVersion: "v1",
          createdAt: Date.now() - i,
        });
      }
      expect(await repo.listHistory()).toHaveLength(20);
      expect(await repo.getHistoryEntry("real-20")).toBeNull();
      await repo.updateSettings({ historyEnabled: false });
      expect(
        await repo.saveHistoryEntry({
          id: "disabled",
          rawQuery: "mont",
          inputSource: "text",
          intent: buildSampleIntent("mont"),
          summaryText: "",
          appliedCount: 0,
          mappingVersion: "v1",
        }),
      ).toBeNull();
      await repo.deleteHistoryEntry("real-0");
      expect(await repo.getHistoryEntry("real-0")).toBeNull();
      jest.spyOn(Date, "now").mockReturnValue(Date.now() + HISTORY_RETENTION_MS);
      expect(await repo.listHistory()).toEqual([]);
      expect(database.prepare("SELECT COUNT(*) AS n FROM search_history").get()).toEqual({ n: 0 });
    } finally {
      await repo.close();
    }
  });

  it("shows failed settings and deletion without claiming success or losing visible history", async () => {
    const repo = new SqliteLocalRepository(createFakeSqliteExecutor(createBackingDb()));
    await repo.saveHistoryEntry({
      id: "kept",
      rawQuery: "mont",
      inputSource: "text",
      intent: buildSampleIntent("mont"),
      summaryText: "",
      appliedCount: 0,
      mappingVersion: "v1",
    });
    let store!: ReturnType<typeof useLocalStore>;
    function StoreHarness() {
      store = useLocalStore();
      return <HomeScreen />;
    }
    await render(
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={repo}>
          <StoreHarness />
        </LocalStoreProvider>
      </HehThemeProvider>,
    );
    await waitFor(() => expect(store.isReady).toBe(true));
    jest.spyOn(repo, "updateSettings").mockRejectedValue(new Error("disk full"));
    await fireEvent.press(screen.getByTestId("home-more-button"));
    await fireEvent.press(screen.getByTestId("more-item-settings"));
    await fireEvent.press(screen.getByTestId("settings-history-toggle"));
    await waitFor(() =>
      expect(screen.getByTestId("storage-notice").props.children).toContain(
        "Ayarlar kaydedilemedi",
      ),
    );
    expect(store.settings.historyEnabled).toBe(true);
    expect(screen.queryByText("Yeni aramalar kaydedilmeyecek.")).toBeNull();
    jest.spyOn(repo, "clearHistory").mockRejectedValue(new Error("locked"));
    await act(async () => expect(await store.clearAllHistory()).toBeNull());
    expect(store.history).toHaveLength(1);
    expect(store.storageError).toContain("Geçmiş temizlenemedi");
    jest.spyOn(repo, "saveHistoryEntry").mockRejectedValue(new Error("full"));
    await act(async () =>
      expect(
        await store.recordSearch({
          id: "fail",
          rawQuery: "mont",
          inputSource: "text",
          intent: buildSampleIntent("mont"),
          summaryText: "",
          appliedCount: 0,
          mappingVersion: "v1",
        }),
      ).toBeNull(),
    );
    expect(store.storageError).toContain("Arama geçmişe kaydedilemedi");
  });

  it("does not claim web persistence when storage is full or overwrite unreadable storage", async () => {
    const descriptor = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
    const setItem = jest.fn(() => {
      throw new Error("quota");
    });
    Object.defineProperty(globalThis, "localStorage", {
      configurable: true,
      value: { getItem: () => null, setItem },
    });
    try {
      const repo = new WebLocalRepository();
      await repo.initialize();
      await expect(repo.updateSettings({ historyEnabled: false })).rejects.toThrow("quota");
      expect((await repo.getSettings()).historyEnabled).toBe(true);
      Object.defineProperty(globalThis, "localStorage", {
        configurable: true,
        value: { getItem: () => "{broken", setItem },
      });
      await expect(new WebLocalRepository().initialize()).rejects.toThrow("Yerel geçmiş okunamadı");
    } finally {
      if (descriptor) Object.defineProperty(globalThis, "localStorage", descriptor);
      else Reflect.deleteProperty(globalThis, "localStorage");
    }
  });

  it("wires MoreMenuModal history, opt-out switch, retention limit, delete, replay, and HomeScreen mode", async () => {
    mockPush.mockClear();
    const sqliteRepo = new SqliteLocalRepository(createFakeSqliteExecutor(createBackingDb()));
    await sqliteRepo.saveHistoryEntry({
      id: "ui-hist-1",
      rawQuery: "beyaz spor ayakkabı",
      inputSource: "text",
      intent: buildSampleIntent("beyaz spor ayakkabı"),
      summaryText: "1 web filtresi",
      appliedCount: 1,
      mappingVersion: "v1.0.0",
      createdAt: 1_700_000_100_000,
    });

    await render(
      <HehThemeProvider initialReduceMotion>
        <LocalStoreProvider repository={sqliteRepo}>
          <HomeScreen />
        </LocalStoreProvider>
      </HehThemeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("home-screen")).toBeTruthy();
      expect(screen.getByTestId("home-voice-button")).toBeTruthy();
    });

    // Open More menu -> history offline -> replay entry closes modal and navigates
    await fireEvent.press(screen.getByTestId("home-more-button"));
    await fireEvent.press(screen.getByTestId("more-item-history"));
    expect(screen.getByTestId("history-entry-ui-hist-1")).toBeTruthy();
    await fireEvent.press(screen.getByTestId("history-replay-ui-hist-1"));
    expect(mockPush).toHaveBeenCalledWith({
      pathname: "/search",
      params: { mode: "text", replayId: "ui-hist-1" },
    });

    // Reopen More menu -> Settings -> switch default input mode, opt-out, limit, and clear history
    await fireEvent.press(screen.getByTestId("home-more-button"));
    await fireEvent.press(screen.getByTestId("more-item-settings"));
    await fireEvent.press(screen.getByTestId("input-option-text"));

    const histSwitch = screen.getByTestId("settings-history-toggle");
    expect(histSwitch.props.accessibilityState).toEqual({ checked: true });
    await fireEvent.press(histSwitch);
    await waitFor(() => {
      expect(screen.getByTestId("settings-history-toggle").props.accessibilityState).toEqual({
        checked: false,
      });
    });

    await fireEvent.press(screen.getByTestId("settings-retention-limit"));
    await fireEvent.press(screen.getByTestId("settings-clear-history"));
    await waitFor(async () => {
      expect(await sqliteRepo.listHistory()).toEqual([]);
    });

    // Returning to main menu and closing reveals HomeScreen switched directly into text input mode
    await fireEvent.press(screen.getByTestId("menu-page-back"));
    await fireEvent.press(screen.getByTestId("more-menu-close"));
    await waitFor(() => {
      expect(screen.getByTestId("text-search-input")).toBeTruthy();
    });
    await sqliteRepo.close();
  });
});
