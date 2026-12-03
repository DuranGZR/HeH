import type { SearchHistoryEntry } from "@/services/storage/types";

export function groupHistoryByDay(entries: readonly SearchHistoryEntry[], now = Date.now()) {
  const today = new Date(now);
  const startToday = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const startYesterday = new Date(
    today.getFullYear(),
    today.getMonth(),
    today.getDate() - 1,
  ).getTime();
  const todayGroup = { label: "Bugün", entries: [] as SearchHistoryEntry[] };
  const yesterdayGroup = { label: "Dün", entries: [] as SearchHistoryEntry[] };
  const previousGroup = { label: "Önceki aramalar", entries: [] as SearchHistoryEntry[] };
  const groups = [todayGroup, yesterdayGroup, previousGroup];
  for (const entry of [...entries].sort((a, b) => b.createdAt - a.createdAt)) {
    const group =
      entry.createdAt >= startToday
        ? todayGroup
        : entry.createdAt >= startYesterday
          ? yesterdayGroup
          : previousGroup;
    group.entries.push(entry);
  }
  return groups.filter((group) => group.entries.length > 0);
}
