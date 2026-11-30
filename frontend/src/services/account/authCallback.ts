/** PKCE callback only; access/refresh tokens in deep links are never accepted. */
export function accountCallbackRoute(raw: string): string | null {
  if (!raw.startsWith("heh://auth/") && !raw.startsWith("/auth/")) return null;
  if (raw.length > 1024 || /[\s\\#]/.test(raw)) return "/account";
  const match = /^(?:heh:\/\/auth|\/auth)\/callback\?code=([A-Za-z0-9_-]{1,512})$/.exec(raw);
  return match ? `/account?code=${match[1]}` : "/account";
}
