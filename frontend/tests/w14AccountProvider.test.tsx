import { useEffect } from "react";
import { act, render, waitFor } from "@testing-library/react-native";
import { Text } from "react-native";
import type { Session } from "@supabase/supabase-js";
import { AccountProvider } from "../src/services/account/AccountProvider";
import { useAccount, type AccountContextValue } from "../src/services/account/context";
import { clearSessionStorage, createAccountClient } from "../src/services/account/authClient";
import { HehApiClient } from "../src/api";
import { MockSearchTransport } from "../src/features/search/demoFixtures";

jest.mock("../src/services/account/authClient", () => ({
  createAccountClient: jest.fn(),
  clearSessionStorage: jest.fn(async () => {}),
}));
const observe = jest.fn((value: AccountContextValue) => value);
function Probe() {
  const value = useAccount();
  useEffect(() => {
    observe(value);
  }, [value]);
  return <Text>{value.user?.id ?? "guest"}</Text>;
}
function latest() {
  const value = observe.mock.calls.at(-1)?.[0];
  if (!value) throw new Error("Provider not rendered");
  return value;
}
function authFixture(initialId: string | null) {
  let current = initialId
    ? ({
        access_token: `unit.${initialId}`,
        user: { id: initialId, email: `${initialId}@example.invalid` },
      } as Session)
    : null;
  let listener: ((event: string, session: Session | null) => void) | undefined;
  const client = {
    auth: {
      getSession: jest.fn(async () => ({ data: { session: current }, error: null })),
      onAuthStateChange: jest.fn((callback: typeof listener) => {
        listener = callback;
        return { data: { subscription: { unsubscribe: jest.fn() } } };
      }),
      startAutoRefresh: jest.fn(),
      stopAutoRefresh: jest.fn(),
      signOut: jest.fn(async () => {
        throw new Error("offline");
      }),
      signInWithOtp: jest.fn(async () => ({ error: null })),
      verifyOtp: jest.fn(async () => ({ data: { session: current }, error: null })),
      exchangeCodeForSession: jest.fn(async () => ({ data: { session: current }, error: null })),
    },
  };
  return {
    client,
    emit: (id: string | null) => {
      current = id
        ? ({ access_token: `unit.${id}`, user: { id, email: `${id}@example.invalid` } } as Session)
        : null;
      listener?.("SIGNED_IN", current);
    },
  };
}

afterEach(() => {
  jest.restoreAllMocks();
  jest.clearAllMocks();
});

it("invalidates in-flight account A responses and staged replay on an account switch", async () => {
  const auth = authFixture("alice");
  (createAccountClient as jest.Mock).mockReturnValue(auth.client);
  let finish: ((value: unknown) => void) | undefined;
  let signal: AbortSignal | undefined;
  jest
    .spyOn(HehApiClient.prototype, "accountRequest")
    .mockImplementation((_path, _token, _method, _body, requestSignal) => {
      signal = requestSignal;
      return new Promise((resolve) => {
        finish = resolve;
      });
    });
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().user?.id).toBe("alice"));
    const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
    const staged = latest().stageReplay({
      id: "saved",
      client_id: "one",
      intent: parsed.intent,
      mapping_version: "v1",
      parser_version: "unknown",
      created_at: new Date().toISOString(),
    });
    expect(latest().getReplay(staged)?.intent).toEqual(parsed.intent);
    const pending = latest()
      .request("/api/v1/history")
      .catch(() => "discarded");
    await waitFor(() => expect(signal).toBeDefined());
    await act(async () => {
      auth.emit("bob");
    });
    expect(signal?.aborted).toBe(true);
    expect(latest().getReplay(staged)).toBeNull();
    finish?.({ items: ["alice-private"] });
    await expect(pending).resolves.toBe("discarded");
    expect(latest().user?.id).toBe("bob");
  } finally {
    await view.unmount();
  }
});

it("signs out locally while offline and removes session/verifier storage", async () => {
  const auth = authFixture("alice");
  const guest = authFixture(null);
  (createAccountClient as jest.Mock).mockReturnValueOnce(auth.client).mockReturnValue(guest.client);
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().user?.id).toBe("alice"));
    await act(async () => {
      await latest().signOut("alice");
    });
    expect(latest().user).toBeNull();
    expect(clearSessionStorage).toHaveBeenCalled();
    expect(auth.client.auth.stopAutoRefresh).toHaveBeenCalled();
    await expect(latest().signOut("different-owner")).rejects.toThrow("Oturum değişti");
  } finally {
    await view.unmount();
  }
});

it("does not exchange an unsolicited callback over an existing account", async () => {
  const auth = authFixture("alice");
  (createAccountClient as jest.Mock).mockReturnValue(auth.client);
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().user?.id).toBe("alice"));
    await expect(latest().completeCallback("one-time-code")).rejects.toThrow("kullanılamıyor");
    expect(auth.client.auth.exchangeCodeForSession).not.toHaveBeenCalled();
  } finally {
    await view.unmount();
  }
});

it("a late restore cannot replace a newer auth event", async () => {
  const auth = authFixture(null);
  let finish:
    ((value: Awaited<ReturnType<typeof auth.client.auth.getSession>>) => void) | undefined;
  auth.client.auth.getSession.mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  (createAccountClient as jest.Mock).mockReturnValue(auth.client);
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await act(async () => {
      auth.emit("bob");
    });
    finish?.({
      data: {
        session: {
          access_token: "unit.alice",
          user: { id: "alice", email: "alice@example.invalid" },
        } as Session,
      },
      error: null,
    });
    await waitFor(() => expect(latest().user?.id).toBe("bob"));
  } finally {
    await view.unmount();
  }
});

it("a secure-storage erase failure disables account use rather than restoring old credentials", async () => {
  const auth = authFixture("alice");
  (createAccountClient as jest.Mock).mockReturnValue(auth.client);
  (clearSessionStorage as jest.Mock).mockRejectedValueOnce(new Error("keychain unavailable"));
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().user?.id).toBe("alice"));
    await act(async () => {
      await expect(latest().signOut("alice")).rejects.toThrow("Oturum deposu");
    });
    expect(latest().user).toBeNull();
    expect(latest().configured).toBe(false);
    expect(latest().error).toContain("temizlenemedi");
  } finally {
    await view.unmount();
  }
});

it("sends email OTP and applies a successfully verified session", async () => {
  const auth = authFixture(null);
  auth.client.auth.verifyOtp.mockResolvedValueOnce({
    data: {
      session: {
        access_token: "unit.alice",
        user: { id: "alice", email: "alice@example.invalid" },
      } as Session,
    },
    error: null,
  });
  (createAccountClient as jest.Mock).mockReturnValue(auth.client);
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().ready).toBe(true));
    await act(async () => {
      await latest().sendCode("alice@example.invalid");
      await latest().verifyCode("alice@example.invalid", "123456");
    });
    expect(auth.client.auth.signInWithOtp).toHaveBeenCalledWith({
      email: "alice@example.invalid",
      options: { emailRedirectTo: "heh://auth/callback" },
    });
    expect(auth.client.auth.verifyOtp).toHaveBeenCalledWith({
      email: "alice@example.invalid",
      token: "123456",
      type: "email",
    });
    expect(latest().user?.id).toBe("alice");
  } finally {
    await view.unmount();
  }
});

it("a verification completing after logout cannot restore the previous account", async () => {
  const auth = authFixture(null);
  const guest = authFixture(null);
  let finish: ((value: Awaited<ReturnType<typeof auth.client.auth.verifyOtp>>) => void) | undefined;
  auth.client.auth.verifyOtp.mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  (createAccountClient as jest.Mock).mockReturnValueOnce(auth.client).mockReturnValue(guest.client);
  const view = await render(
    <AccountProvider>
      <Probe />
    </AccountProvider>,
  );
  try {
    await waitFor(() => expect(latest().ready).toBe(true));
    const pending = latest()
      .verifyCode("alice@example.invalid", "123456")
      .catch(() => "discarded");
    await act(async () => {
      await latest().signOut();
    });
    finish?.({
      data: {
        session: {
          access_token: "unit.alice",
          user: { id: "alice", email: "alice@example.invalid" },
        } as Session,
      },
      error: null,
    });
    await expect(pending).resolves.toBe("discarded");
    expect(latest().user).toBeNull();
  } finally {
    await view.unmount();
  }
});
