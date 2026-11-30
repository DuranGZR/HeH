import type { SearchIntentV2Output } from "@/api";

/** Stored JSON is untrusted; reject shapes that break replay before calling the API. */
export function isHistoryIntent(value: unknown): value is SearchIntentV2Output {
  if (!value || typeof value !== "object") return false;
  const intent = value as Partial<SearchIntentV2Output>;
  return (
    typeof intent.raw_query === "string" &&
    typeof intent.normalized_query === "string" &&
    Array.isArray(intent.criteria) &&
    intent.criteria.every(
      (node) =>
        node &&
        typeof node === "object" &&
        typeof node.id === "string" &&
        typeof node.field === "string" &&
        typeof node.operator === "string" &&
        typeof node.display_label === "string",
    ) &&
    (intent.logic_groups === undefined ||
      (Array.isArray(intent.logic_groups) &&
        intent.logic_groups.every(
          (group) =>
            group &&
            typeof group === "object" &&
            (group.operator === "all_of" ||
              group.operator === "any_of" ||
              group.operator === "not") &&
            Array.isArray(group.criterion_ids) &&
            group.criterion_ids.every((id: unknown) => typeof id === "string"),
        )))
  );
}
