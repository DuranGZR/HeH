import { createContext, useContext } from "react";
import type { CloudSearch } from "@/api";
import type { SearchHistoryEntry } from "@/services/storage";

export interface AccountContextValue {
  ready: boolean;
  configured: boolean;
  user: { id: string; email: string } | null;
  error: string | null;
  sendCode: (email: string) => Promise<void>;
  verifyCode: (email: string, code: string) => Promise<void>;
  completeCallback: (code: string) => Promise<void>;
  signOut: (expectedUserId?: string) => Promise<void>;
  request: <T>(
    path: string,
    method?: "GET" | "POST" | "PATCH" | "DELETE",
    body?: unknown,
  ) => Promise<T>;
  stageReplay: (search: CloudSearch) => string;
  getReplay: (key: string) => SearchHistoryEntry | null;
}
export const unavailable = async (): Promise<never> => {
  throw new Error("Hesap girişi şu anda kullanılamıyor.");
};
export const AccountContext = createContext<AccountContextValue>({
  ready: true,
  configured: false,
  user: null,
  error: null,
  sendCode: unavailable,
  verifyCode: unavailable,
  completeCallback: unavailable,
  signOut: unavailable,
  request: unavailable,
  stageReplay: () => {
    throw new Error("Oturum gerekli.");
  },
  getReplay: () => null,
});
export const useAccount = () => useContext(AccountContext);
