import { createClient } from "@supabase/supabase-js";
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

const STORAGE_KEY = "heh.auth.session";

export async function clearSessionStorage(): Promise<void> {
  if (Platform.OS === "web") return;
  for (const key of [STORAGE_KEY, `${STORAGE_KEY}-code-verifier`, `${STORAGE_KEY}-user`]) {
    await SecureStore.deleteItemAsync(key);
  }
}

/** No account configuration leaves all guest features usable. Web sessions stay in memory. */
export function createAccountClient() {
  const url = process.env.EXPO_PUBLIC_SUPABASE_URL?.trim();
  const key = process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim();
  if (
    !url ||
    !key ||
    !/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(url) ||
    !/^sb_publishable_[A-Za-z0-9_-]{16,}$/.test(key)
  )
    return null;
  return createClient(url, key, {
    global: {
      fetch: async (input, init) => {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 10000);
        try {
          return await fetch(input, { ...init, signal: controller.signal, redirect: "error" });
        } finally {
          clearTimeout(timer);
        }
      },
    },
    auth: {
      storageKey: STORAGE_KEY,
      flowType: "pkce",
      detectSessionInUrl: false,
      persistSession: Platform.OS !== "web",
      autoRefreshToken: false,
      storage:
        Platform.OS === "web"
          ? undefined
          : {
              getItem: (name: string) => SecureStore.getItemAsync(name),
              setItem: (name: string, value: string) =>
                SecureStore.setItemAsync(name, value, {
                  keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
                }),
              removeItem: (name: string) => SecureStore.deleteItemAsync(name),
            },
    },
  });
}
