import { parseWidgetDeepLink } from "@/services/widgets/deepLink";
import { beginWidgetLaunch } from "@/services/widgets/launchMetrics";
import { accountCallbackRoute } from "@/services/account/authCallback";

/** Expo Router calls this for both initial URLs and subsequent native linking events. */
export function redirectSystemPath({ path, initial }: { path: string; initial: boolean }): string {
  try {
    const callback = accountCallbackRoute(path);
    if (callback) return callback;
    const raw = path.startsWith("/search?") ? `heh://${path.slice(1)}` : path;
    const target = parseWidgetDeepLink(raw);
    if (target.destination !== "search") return "/";
    const launch = beginWidgetLaunch(target.mode, initial);
    return `/search?mode=${target.mode}&widgetLaunch=${launch}`;
  } catch {
    return "/";
  }
}
