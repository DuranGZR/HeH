import { useCallback, useEffect, useRef, useState, type PropsWithChildren } from "react";
import { AppState } from "react-native";
import type { Session } from "@supabase/supabase-js";
import { HehApiClient, HehApiError, type CloudSearch } from "@/api";
import { isHistoryIntent } from "@/services/storage/historySnapshot";
import type { SearchHistoryEntry } from "@/services/storage";
import { AccountContext, unavailable, type AccountContextValue } from "./context";
import { clearSessionStorage, createAccountClient } from "./authClient";

/** Session changes invalidate all in-flight cloud responses; tokens never enter query/history stores. */
export function AccountProvider({ children }: PropsWithChildren) {
  const [client, setClient] = useState(createAccountClient);
  const [api] = useState(() => new HehApiClient());
  const [ready, setReady] = useState(!client);
  const [user, setUser] = useState<AccountContextValue["user"]>(null);
  const [error, setError] = useState<string | null>(null);
  const identity = useRef<string | null>(null);
  const epoch = useRef(0);
  const requests = useRef(new Set<AbortController>());
  const signingOut = useRef(false);
  const authGeneration = useRef(0);
  const replay = useRef<{ owner: string; key: string; entry: SearchHistoryEntry } | null>(null);
  const replaySequence = useRef(0);
  const invalidateRequests = useCallback(() => {
    epoch.current++;
    for (const controller of requests.current) controller.abort();
    requests.current.clear();
  }, []);

  const applySession = useCallback(
    (session: Session | null) => {
      const next = session?.user.id ?? null;
      if (identity.current !== next) {
        replay.current = null;
        invalidateRequests();
        identity.current = next;
      }
      setUser(session ? { id: session.user.id, email: session.user.email ?? "" } : null);
      setReady(true);
    },
    [invalidateRequests],
  );

  useEffect(() => {
    if (!client) return;
    signingOut.current = false;
    let active = true;
    let eventSeen = false;
    const {
      data: { subscription },
    } = client.auth.onAuthStateChange((_event, session) => {
      if (active && !signingOut.current) {
        eventSeen = true;
        applySession(session);
      }
    });
    void client.auth
      .getSession()
      .then(({ data, error: sessionError }) => {
        if (!active || signingOut.current || eventSeen) return;
        if (sessionError) setError("Oturum geri yüklenemedi; yeniden giriş yapabilirsin.");
        applySession(sessionError ? null : data.session);
      })
      .catch(() => {
        if (active && !signingOut.current && !eventSeen) {
          applySession(null);
          setError("Güvenli oturum deposu kullanılamıyor.");
        }
      });
    if (AppState.currentState === "active") client.auth.startAutoRefresh();
    const listener = AppState.addEventListener("change", (state) => {
      if (state === "active") client.auth.startAutoRefresh();
      else client.auth.stopAutoRefresh();
    });
    return () => {
      active = false;
      subscription.unsubscribe();
      listener.remove();
      client.auth.stopAutoRefresh();
      invalidateRequests();
    };
  }, [applySession, client, invalidateRequests]);

  const sendCode = useCallback(
    async (email: string) => {
      if (!client) return unavailable();
      if (signingOut.current) throw new Error("Çıkış işleminin bitmesini bekle.");
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254)
        throw new Error("Geçerli bir e-posta gir.");
      const { error: failure } = await client.auth.signInWithOtp({
        email,
        options: { emailRedirectTo: "heh://auth/callback" },
      });
      if (failure) throw new Error("Kod gönderilemedi. Biraz bekleyip tekrar dene.");
    },
    [client],
  );
  const verifyCode = useCallback(
    async (email: string, code: string) => {
      if (!client) return unavailable();
      if (signingOut.current) throw new Error("Çıkış işleminin bitmesini bekle.");
      if (!/^[0-9]{6,10}$/.test(code)) throw new Error("E-postandaki doğrulama kodunu gir.");
      const started = authGeneration.current;
      const { data, error: failure } = await client.auth.verifyOtp({
        email,
        token: code,
        type: "email",
      });
      if (started !== authGeneration.current) throw new Error("Oturum değişti; yeniden dene.");
      if (failure || !data.session) throw new Error("Kod geçersiz veya süresi dolmuş.");
      applySession(data.session);
    },
    [applySession, client],
  );
  const completeCallback = useCallback(
    async (code: string) => {
      if (!client) return unavailable();
      if (signingOut.current) throw new Error("Çıkış işleminin bitmesini bekle.");
      if (identity.current || !/^[A-Za-z0-9_-]{1,512}$/.test(code))
        throw new Error("Bu giriş bağlantısı kullanılamıyor.");
      const started = authGeneration.current;
      const { data, error: failure } = await client.auth.exchangeCodeForSession(code);
      if (started !== authGeneration.current) throw new Error("Oturum değişti; yeniden dene.");
      if (failure || !data.session)
        throw new Error("Giriş bağlantısı geçersiz veya bu cihazda başlatılmadı.");
      applySession(data.session);
    },
    [applySession, client],
  );
  const signOut = useCallback(
    async (expectedUserId?: string) => {
      if (expectedUserId && identity.current !== expectedUserId) throw new Error("Oturum değişti.");
      authGeneration.current++;
      signingOut.current = true;
      applySession(null);
      setReady(false);
      client?.auth.stopAutoRefresh();
      try {
        await client?.auth.signOut({ scope: "local" }).catch(() => {});
        await clearSessionStorage();
        setClient(createAccountClient());
      } catch {
        setClient(null);
        setReady(true);
        setError(
          "Güvenli oturum deposu temizlenemedi. Cihaz ayarlarından uygulama verilerini temizle.",
        );
        throw new Error("Oturum deposu temizlenemedi.");
      }
    },
    [applySession, client],
  );
  const request = useCallback(
    async <T,>(
      path: string,
      method: "GET" | "POST" | "PATCH" | "DELETE" = "GET",
      body?: unknown,
    ): Promise<T> => {
      if (!client || !identity.current) throw new Error("Önce giriş yap.");
      const started = epoch.current;
      const owner = identity.current;
      const controller = new AbortController();
      requests.current.add(controller);
      try {
        const { data, error: failure } = await client.auth.getSession();
        if (failure || !data.session || data.session.user.id !== owner || epoch.current !== started)
          throw new Error("Oturum değişti; yeniden dene.");
        const result = await api.accountRequest<T>(
          path,
          data.session.access_token,
          method,
          body,
          controller.signal,
        );
        if (epoch.current !== started) throw new Error("Oturum değişti; yeniden dene.");
        return result;
      } catch (failure) {
        if (
          failure instanceof HehApiError &&
          failure.status === 401 &&
          identity.current === owner
        ) {
          await signOut(owner);
        }
        throw failure;
      } finally {
        requests.current.delete(controller);
      }
    },
    [api, client, signOut],
  );
  const stageReplay = useCallback((search: CloudSearch) => {
    if (!identity.current || !isHistoryIntent(search.intent)) throw new Error("Kayıt açılamadı.");
    const key = `cloud-${++replaySequence.current}`;
    replay.current = {
      owner: identity.current,
      key,
      entry: {
        id: key,
        rawQuery: search.intent.raw_query,
        intent: search.intent,
        inputSource: search.intent.input_source === "voice" ? "voice" : "text",
        summaryText: search.intent.normalized_query,
        appliedCount: 0,
        mappingVersion: search.mapping_version,
        createdAt: Date.parse(search.created_at),
      },
    };
    return key;
  }, []);
  const getReplay = useCallback(
    (key: string) =>
      replay.current?.owner === identity.current && replay.current.key === key
        ? replay.current.entry
        : null,
    [],
  );
  return (
    <AccountContext.Provider
      value={{
        ready,
        configured: client !== null,
        user,
        error,
        sendCode,
        verifyCode,
        completeCallback,
        signOut,
        request,
        stageReplay,
        getReplay,
      }}
    >
      {children}
    </AccountContext.Provider>
  );
}
