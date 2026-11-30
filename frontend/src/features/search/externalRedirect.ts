import { Linking, Platform } from "react-native";

const ALLOWED_EXTERNAL_HOSTS = new Set(["www.trendyol.com"]);
const ALLOWED_TRENDYOL_QUERY_PARAMS = new Set([
  "q",
  "wc",
  "wg",
  "wb",
  "wcl",
  "vr",
  "prc",
  "pi",
  "sst",
]);
const VERIFIED_FACET_PATH_REGEX = /^\/[a-z0-9-]+-x-[bgcr][1-9]\d{0,9}(?:-[bgcr][1-9]\d{0,9})*$/;
const ENCODED_CONTROL_CHAR_REGEX = /%(?:0[0-9a-f]|1[0-9a-f]|7f)/i;
const MAX_EXTERNAL_URL_LENGTH = 2048;

function hasForbiddenControlOrSpace(rawUrl: string): boolean {
  if (/\s/.test(rawUrl) || ENCODED_CONTROL_CHAR_REGEX.test(rawUrl)) {
    return true;
  }
  for (let i = 0; i < rawUrl.length; i += 1) {
    const code = rawUrl.charCodeAt(i);
    if (code < 32 || code === 127) {
      return true;
    }
  }
  return false;
}

/**
 * Enforce HTTPS, allowlisted host, credential/port/fragment/control-char safety,
 * route allowlist (`/sr` or verified `-x-` SEO path), and query parameter allowlisting.
 */
export function validateExternalProviderUrl(rawUrl: string): boolean {
  if (!rawUrl || rawUrl.length > MAX_EXTERNAL_URL_LENGTH || hasForbiddenControlOrSpace(rawUrl)) {
    return false;
  }
  if (!/^https:\/\/www\.trendyol\.com\//i.test(rawUrl) || /[\\#]/.test(rawUrl)) {
    return false;
  }
  try {
    const parsed = new URL(rawUrl);
    if (
      parsed.protocol !== "https:" ||
      !ALLOWED_EXTERNAL_HOSTS.has(parsed.hostname.toLowerCase()) ||
      parsed.username !== "" ||
      parsed.password !== "" ||
      parsed.port !== "" ||
      parsed.hash !== ""
    ) {
      return false;
    }

    const pathname = parsed.pathname;
    const rawPathname = rawUrl.slice(rawUrl.indexOf("/", 8)).split("?")[0];
    if (pathname !== rawPathname) return false;
    const isCanonicalSearch = pathname === "/sr";
    const facetParts = pathname.split("-x-");
    const fields = (facetParts[1] ?? "").split("-").map((part) => part[0]);
    const isVerifiedFacetPath =
      facetParts.length === 2 &&
      VERIFIED_FACET_PATH_REGEX.test(pathname) &&
      new Set(fields).size === fields.length &&
      fields[fields.length - 1] === "c";
    if (!isCanonicalSearch && !isVerifiedFacetPath) {
      return false;
    }

    const seenKeys = new Set<string>();
    const valuePatterns: Readonly<Record<string, RegExp>> = {
      wc: /^[1-9]\d{0,9}$/,
      wg: /^[1-9]\d{0,9}$/,
      wcl: /^[1-9]\d{0,9}$/,
      wb: /^[1-9]\d{0,9}(?:,[1-9]\d{0,9})*$/,
      vr: /^size\|[a-zA-Z0-9_.-]{1,64}$/,
      prc: /^\d{1,10}-(?:\d{1,10}|\*)$/,
    };
    for (const [key, value] of parsed.searchParams.entries()) {
      if (!ALLOWED_TRENDYOL_QUERY_PARAMS.has(key) || seenKeys.has(key)) {
        return false;
      }
      seenKeys.add(key);
      if (Array.from(value).some((char) => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) {
        return false;
      }
      if (valuePatterns[key] && !valuePatterns[key].test(value)) return false;
    }

    return true;
  } catch {
    return false;
  }
}

export interface SafeRedirectDeps {
  readonly canOpenUrl?: (url: string) => Promise<boolean>;
  readonly openPrimaryUrl?: (url: string) => Promise<void>;
  readonly openFallbackUrl?: (url: string) => Promise<void>;
}

export interface ExternalRedirectResult {
  readonly opened: boolean;
  readonly target: "primary" | "fallback_browser" | "blocked" | "failed";
  readonly url: string;
  readonly errorMessage?: string;
}

/**
 * Safely launch a validated Trendyol URL via universal/deep link handler first,
 * falling back cleanly to HTTPS browser opening if deep-link handling is unavailable.
 */
export async function launchSafeProviderRedirect(
  rawUrl: string,
  deps?: SafeRedirectDeps,
): Promise<ExternalRedirectResult> {
  if (!validateExternalProviderUrl(rawUrl)) {
    return {
      opened: false,
      target: "blocked",
      url: rawUrl,
      errorMessage: "Güvenli Trendyol bağlantısı doğrulanamadı.",
    };
  }

  const openDefaultUrl = async (url: string): Promise<void> => {
    if (
      Platform.OS === "web" &&
      typeof window !== "undefined" &&
      typeof window.open === "function"
    ) {
      // noopener intentionally returns null even when the tab opened; never open it twice.
      window.open(url, "_blank", "noopener,noreferrer");
      return;
    }
    await Linking.openURL(url);
  };

  const canOpen = deps?.canOpenUrl ?? ((url: string) => Linking.canOpenURL(url));
  const openPrimary = deps?.openPrimaryUrl ?? openDefaultUrl;
  const openFallback = deps?.openFallbackUrl ?? openDefaultUrl;

  try {
    const supported = Platform.OS === "web" && !deps?.canOpenUrl ? true : await canOpen(rawUrl);
    if (supported) {
      await openPrimary(rawUrl);
      return {
        opened: true,
        target: "primary",
        url: rawUrl,
      };
    }
  } catch {
    // Fall through cleanly to HTTPS browser fallback below.
  }

  try {
    await openFallback(rawUrl);
    return {
      opened: true,
      target: "fallback_browser",
      url: rawUrl,
    };
  } catch {
    return {
      opened: false,
      target: "failed",
      url: rawUrl,
      errorMessage: "Bağlantı açılamadı.",
    };
  }
}
