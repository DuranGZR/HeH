import { Platform } from "react-native";
import { createClient } from "@supabase/supabase-js";
import * as SecureStore from "expo-secure-store";
import { clearSessionStorage, createAccountClient } from "../src/services/account/authClient";
import { redirectSystemPath } from "../app/+native-intent";
import { HehApiClient } from "../src/api";

jest.mock("@supabase/supabase-js", () => ({ createClient: jest.fn(() => ({})) }));
jest.mock("expo-secure-store", () => ({
  AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: 1,
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
  deleteItemAsync: jest.fn(),
}));

const originalUrl = process.env.EXPO_PUBLIC_SUPABASE_URL;
const originalKey = process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
afterEach(() => {
  jest.restoreAllMocks();
  jest.clearAllMocks();
  if (originalUrl === undefined) delete process.env.EXPO_PUBLIC_SUPABASE_URL;
  else process.env.EXPO_PUBLIC_SUPABASE_URL = originalUrl;
  if (originalKey === undefined) delete process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  else process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY = originalKey;
});

it("requires a pinned HTTPS project and public publishable key without breaking guest mode", () => {
  delete process.env.EXPO_PUBLIC_SUPABASE_URL;
  delete process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  expect(createAccountClient()).toBeNull();
  process.env.EXPO_PUBLIC_SUPABASE_URL = "https://project.supabase.co";
  process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY = "sb_secret_must_not_be_in_a_mobile_bundle";
  expect(createAccountClient()).toBeNull();
  expect(createClient).not.toHaveBeenCalled();
});

it("uses native secure storage for PKCE/session and no web localStorage persistence", async () => {
  process.env.EXPO_PUBLIC_SUPABASE_URL = "https://project.supabase.co";
  process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_unit_test_public_placeholder";
  jest.replaceProperty(Platform, "OS", "ios");
  createAccountClient();
  const calls = (createClient as jest.Mock).mock.calls;
  const options = calls[0]?.[2] as {
    auth: {
      flowType: string;
      detectSessionInUrl: boolean;
      persistSession: boolean;
      storage: { setItem: (key: string, value: string) => Promise<void> };
    };
  };
  expect(options.auth.flowType).toBe("pkce");
  expect(options.auth.detectSessionInUrl).toBe(false);
  await options.auth.storage.setItem("heh.auth.session", "test-session");
  expect(SecureStore.setItemAsync).toHaveBeenCalledWith("heh.auth.session", "test-session", {
    keychainAccessible: 1,
  });
  await clearSessionStorage();
  expect(SecureStore.deleteItemAsync).toHaveBeenCalledWith("heh.auth.session-code-verifier");
  jest.replaceProperty(Platform, "OS", "web");
  createAccountClient();
  expect(
    (calls.at(-1)?.[2] as { auth: { persistSession: boolean; storage: unknown } }).auth,
  ).toEqual(expect.objectContaining({ persistSession: false, storage: undefined }));
});

it.each([
  "heh://auth/callback?access_token=secret#refresh_token=secret",
  "heh://auth/callback?code=one&code=two",
  "heh://auth/callback?code=%0a",
  "heh://auth/callback?code=ok#",
  "heh://auth/callback?code=ok&next=https://evil.test",
])("rejects unsafe callback: %s", (path) => {
  expect(redirectSystemPath({ path, initial: true })).toBe("/account");
});

it("routes only an authorization code and preserves widget entry", () => {
  expect(
    redirectSystemPath({ path: "heh://auth/callback?code=one_time-code", initial: false }),
  ).toBe("/account?code=one_time-code");
  expect(redirectSystemPath({ path: "heh://search?mode=voice", initial: false })).toMatch(
    /^\/search\?mode=voice&widgetLaunch=/,
  );
});

it("restricts bearer transport paths, refuses redirects and supports empty DELETE responses", async () => {
  const fetchMock = jest.fn(async () => new Response(null, { status: 204 }));
  const api = new HehApiClient({ baseUrl: "https://api.example.invalid", fetchImpl: fetchMock });
  await expect(
    api.accountRequest(
      "/api/v1/history/12345678-1234-1234-1234-123456789012",
      "unit.token",
      "DELETE",
    ),
  ).resolves.toBeUndefined();
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/api/v1/history/"),
    expect.objectContaining({
      redirect: "error",
      cache: "no-store",
      headers: expect.objectContaining({ Authorization: "Bearer unit.token" }),
    }),
  );
  expect(() => api.accountRequest("https://evil.test", "unit.token")).toThrow("Invalid account");
  expect(() => api.accountRequest("/api/v1/account", "unit\r\ntoken")).toThrow("Invalid account");
});
