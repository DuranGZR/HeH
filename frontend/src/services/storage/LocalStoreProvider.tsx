import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { AppState, Platform } from "react-native";

import { useHehTheme } from "@/theme";

import { openNativeSqliteExecutor } from "./sqliteDriver";
import { SqliteLocalRepository } from "./sqliteRepository";
import {
  DEFAULT_APP_SETTINGS,
  type AppSettings,
  type LocalStorageRepository,
  type SaveHistoryEntryInput,
  type SearchHistoryEntry,
} from "./types";
import { WebLocalRepository } from "./webStorageRepository";

export interface LocalStoreContextValue {
  readonly isReady: boolean;
  readonly settings: AppSettings;
  readonly history: readonly SearchHistoryEntry[];
  readonly storageError: string | null;
  readonly updateSettings: (patch: Partial<AppSettings>) => Promise<AppSettings | null>;
  readonly recordSearch: (input: SaveHistoryEntryInput) => Promise<SearchHistoryEntry | null>;
  readonly getHistoryById: (id: string) => Promise<SearchHistoryEntry | null>;
  readonly deleteHistoryItem: (id: string) => Promise<boolean>;
  readonly clearAllHistory: () => Promise<number | null>;
  readonly exportHistory: () => Promise<string | null>;
}

const FALLBACK_LOCAL_STORE: LocalStoreContextValue = {
  isReady: true,
  settings: DEFAULT_APP_SETTINGS,
  history: [],
  storageError: null,
  updateSettings: async (patch) => ({ ...DEFAULT_APP_SETTINGS, ...patch }),
  recordSearch: async () => null,
  getHistoryById: async () => null,
  deleteHistoryItem: async () => false,
  clearAllHistory: async () => 0,
  exportHistory: async () => JSON.stringify({ schema_version: "1.0", history: [] }),
};

const LocalStoreContext = createContext<LocalStoreContextValue>(FALLBACK_LOCAL_STORE);

async function createPlatformRepository(): Promise<LocalStorageRepository> {
  if (Platform.OS === "web") {
    return new WebLocalRepository();
  }
  const db = await openNativeSqliteExecutor("heh_local.db");
  return new SqliteLocalRepository(db);
}

export interface LocalStoreProviderProps extends PropsWithChildren {
  readonly repository?: LocalStorageRepository;
}

/**
 * Provides reactive device-local settings and bounded SQLite search history across routes.
 */
export function LocalStoreProvider({ children, repository }: LocalStoreProviderProps) {
  const { setMode } = useHehTheme();
  const setModeRef = useRef(setMode);
  useEffect(() => {
    setModeRef.current = setMode;
  }, [setMode]);
  const repoRef = useRef<LocalStorageRepository | null>(repository ?? null);
  const pendingRepoRef = useRef<Promise<LocalStorageRepository> | null>(null);
  const fallbackWarningRef = useRef<string | null>(null);
  const [isReady, setIsReady] = useState(false);
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_APP_SETTINGS);
  const [history, setHistory] = useState<readonly SearchHistoryEntry[]>([]);
  const [storageError, setStorageError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    repoRef.current = null;
    fallbackWarningRef.current = null;
    const pending = (async (): Promise<LocalStorageRepository> => {
      let repo: LocalStorageRepository | null = null;
      try {
        repo = repository ?? (await createPlatformRepository());
        await repo.initialize();
        const [loadedSettings, loadedHistory] = await Promise.all([
          repo.getSettings(),
          repo.listHistory(),
        ]);
        if (!cancelled) {
          repoRef.current = repo;
          setSettings(loadedSettings);
          setHistory(loadedHistory);
          setModeRef.current(loadedSettings.themeMode);
          setStorageError(null);
        }
        return repo;
      } catch {
        if (repo && !repository) await repo.close().catch(() => {});
        // Fallback cleanly to in-memory web/ephemeral store so guest search remains available.
        const fallback = new WebLocalRepository(false);
        await fallback.initialize();
        if (!cancelled) {
          repoRef.current = fallback;
          fallbackWarningRef.current =
            "Cihaz deposu başlatılamadı; tercihler geçici oturumda tutuluyor.";
          setSettings(DEFAULT_APP_SETTINGS);
          setHistory([]);
          setModeRef.current(DEFAULT_APP_SETTINGS.themeMode);
          setStorageError(fallbackWarningRef.current);
        }
        return fallback;
      } finally {
        if (!cancelled) {
          setIsReady(true);
        }
      }
    })();
    pendingRepoRef.current = pending;

    return () => {
      cancelled = true;
      void pending
        .then((repo) => {
          if (repo !== repository) return repo.close();
        })
        .catch(() => {});
    };
  }, [repository]);

  const ensureRepo = useCallback(async (): Promise<LocalStorageRepository> => {
    if (pendingRepoRef.current) return pendingRepoRef.current;
    if (repoRef.current) {
      return repoRef.current;
    }
    throw new Error("Cihaz deposu henüz hazır değil.");
  }, []);

  const updateSettings = useCallback(
    async (patch: Partial<AppSettings>): Promise<AppSettings | null> => {
      try {
        const repo = await ensureRepo();
        const updated = await repo.updateSettings(patch);
        setSettings(updated);
        if (patch.themeMode !== undefined) {
          setMode(updated.themeMode);
        }
        setHistory(await repo.listHistory());
        setStorageError(fallbackWarningRef.current);
        return updated;
      } catch {
        setStorageError("Ayarlar kaydedilemedi. Depolama alanını kontrol edip tekrar dene.");
        return null;
      }
    },
    [ensureRepo, setMode],
  );

  const recordSearch = useCallback(
    async (input: SaveHistoryEntryInput): Promise<SearchHistoryEntry | null> => {
      try {
        const repo = await ensureRepo();
        const saved = await repo.saveHistoryEntry(input);
        if (!saved) return null;
        setHistory(await repo.listHistory());
        setStorageError(fallbackWarningRef.current);
        return saved;
      } catch {
        setStorageError("Arama geçmişe kaydedilemedi. Aramaya devam edebilirsin.");
        return null;
      }
    },
    [ensureRepo],
  );

  const getHistoryById = useCallback(
    async (id: string): Promise<SearchHistoryEntry | null> => {
      try {
        const repo = await ensureRepo();
        return await repo.getHistoryEntry(id);
      } catch {
        setStorageError("Kayıtlı arama okunamadı. Tekrar dene.");
        return null;
      }
    },
    [ensureRepo],
  );

  const deleteHistoryItem = useCallback(
    async (id: string): Promise<boolean> => {
      try {
        const repo = await ensureRepo();
        await repo.deleteHistoryEntry(id);
        setHistory(await repo.listHistory());
        setStorageError(fallbackWarningRef.current);
        return true;
      } catch {
        setStorageError("Kayıt silinemedi. Tekrar dene.");
        return false;
      }
    },
    [ensureRepo],
  );

  const clearAllHistory = useCallback(async (): Promise<number | null> => {
    try {
      const repo = await ensureRepo();
      const removed = await repo.clearHistory();
      setHistory([]);
      setStorageError(fallbackWarningRef.current);
      return removed;
    } catch {
      setStorageError("Geçmiş temizlenemedi. Tekrar dene.");
      return null;
    }
  }, [ensureRepo]);

  const exportHistory = useCallback(async () => {
    try {
      const repo = await ensureRepo();
      const entries = await repo.listHistory();
      setHistory(entries);
      return JSON.stringify(
        { schema_version: "1.0", exported_at: new Date().toISOString(), history: entries },
        null,
        2,
      );
    } catch {
      setStorageError("Geçmiş dışa aktarılamadı.");
      return null;
    }
  }, [ensureRepo]);

  useEffect(() => {
    let active = true;
    const subscription = AppState.addEventListener("change", (state) => {
      if (state === "active")
        void ensureRepo()
          .then((repo) => repo.listHistory())
          .then((entries) => {
            if (active) setHistory(entries);
          })
          .catch(() => {
            if (active) setStorageError("Geçmiş yenilenemedi.");
          });
    });
    return () => {
      active = false;
      subscription.remove();
    };
  }, [ensureRepo]);

  const value = useMemo<LocalStoreContextValue>(
    () => ({
      isReady,
      settings,
      history,
      storageError,
      updateSettings,
      recordSearch,
      getHistoryById,
      deleteHistoryItem,
      clearAllHistory,
      exportHistory,
    }),
    [
      clearAllHistory,
      exportHistory,
      deleteHistoryItem,
      getHistoryById,
      history,
      isReady,
      recordSearch,
      settings,
      storageError,
      updateSettings,
    ],
  );

  return <LocalStoreContext.Provider value={value}>{children}</LocalStoreContext.Provider>;
}

/** Read current local preferences, offline history entries, and persistence actions. */
export function useLocalStore(): LocalStoreContextValue {
  return useContext(LocalStoreContext);
}
