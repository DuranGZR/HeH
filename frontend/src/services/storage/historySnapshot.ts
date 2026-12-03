import type { SearchIntentV2Output } from "@/api";

/** Stored JSON is untrusted; reject shapes that break replay before calling the API. */
export function isHistoryIntent(value: unknown): value is SearchIntentV2Output {
  if (!value || typeof value !== "object") return false;
  const intent = value as Partial<SearchIntentV2Output>;
  return (
    (intent.schema_version === undefined ||
      intent.schema_version === "2.0.0" ||
      intent.schema_version === "2.1.0" ||
      intent.schema_version === "2.2.0") &&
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
        ))) &&
    validExpression(intent) &&
    validReplacements(intent) &&
    validRelations(intent)
  );
}

function validReplacements(intent: Partial<SearchIntentV2Output>): boolean {
  if (intent.replacements === undefined) return true;
  if (!Array.isArray(intent.replacements) || intent.replacements.length > 1) return false;
  return intent.replacements.every((event) => {
    if (!event || typeof event !== "object") return false;
    const previous = event.previous;
    const target = intent.criteria?.find((c) => c.id === event.replacement_id);
    const query = intent.normalized_query ?? "";
    return (
      (event.relation === undefined || event.relation === "replaces") &&
      previous &&
      typeof previous === "object" &&
      previous.field === target?.field &&
      (previous.field !== "price" ||
        (previous.value !== null &&
          typeof previous.value === "object" &&
          !Array.isArray(previous.value) &&
          ("min_amount" in previous.value || "max_amount" in previous.value))) &&
      typeof previous.id === "string" &&
      typeof previous.display_label === "string" &&
      !intent.criteria?.some((c) => c.id === previous.id) &&
      target &&
      target.operator === previous.operator &&
      (previous.required ?? true) === (target.required ?? true) &&
      (previous.modality ?? "must") === (target.modality ?? "must") &&
      typeof previous.source_span === "string" &&
      previous.source_span.length > 0 &&
      Number.isInteger(previous.span_start) &&
      Number.isInteger(previous.span_end) &&
      (previous.span_start ?? -1) >= 0 &&
      (previous.span_end ?? 0) > (previous.span_start ?? 0) &&
      query.slice(previous.span_start ?? 0, previous.span_end ?? 0) === previous.source_span &&
      Number.isInteger(event.marker_start) &&
      Number.isInteger(event.marker_end) &&
      event.marker_start >= (previous.span_end ?? 0) &&
      event.marker_end > event.marker_start &&
      event.marker_end <= query.length &&
      (event.marker === "pardon" || event.marker === "demek istedim") &&
      query.slice(event.marker_start, event.marker_end) === event.marker
    );
  });
}

function validRelations(intent: Partial<SearchIntentV2Output>): boolean {
  if (intent.relations === undefined) return true;
  if (
    !Array.isArray(intent.relations) ||
    intent.relations.length > 32 ||
    (intent.relations.length > 0 && intent.schema_version !== "2.2.0")
  )
    return false;
  return intent.relations.every((r) => {
    if (!r || typeof r !== "object" || r.source_id === r.target_id) return false;
    const source = intent.criteria?.find((c) => c.id === r.source_id);
    const target = intent.criteria?.find((c) => c.id === r.target_id);
    if (!source || !target || source.operator === "not_in" || target.operator === "not_in")
      return false;
    if (r.kind === "conditional")
      return (
        source.field === "brand" && target.field === "color" && intent.intent_type === "ambiguous"
      );
    if (r.kind === "fallback_to")
      return (
        source.field === "brand" && target.field === "brand" && intent.intent_type === "ambiguous"
      );
    if (r.kind === "model_of") return source.field === "model" && target.field === "brand";
    if (r.kind === "attribute_of")
      return source.field === "attribute" && ["category", "model"].includes(target.field);
    return (
      r.kind === "compatible_with" &&
      source.field === "category" &&
      target.field === "model" &&
      ["telefon_kilifi", "laptop_kilifi", "saat_kordonu"].includes(String(source.value))
    );
  });
}

function validExpression(intent: Partial<SearchIntentV2Output>): boolean {
  if (intent.expression == null)
    return intent.schema_version !== "2.1.0" && intent.schema_version !== "2.2.0";
  if (
    !["2.1.0", "2.2.0"].includes(intent.schema_version ?? "") ||
    (intent.logic_groups?.length ?? 0) > 0
  )
    return false;
  const criteria = new Map((intent.criteria ?? []).map((c) => [c.id, c]));
  if (criteria.size !== intent.criteria?.length) return false;
  const referenced = new Set<string>();
  const pending: Array<{ node: unknown; depth: number; allowPreference: boolean }> = [
    { node: intent.expression, depth: 1, allowPreference: true },
  ];
  let count = 0;
  while (pending.length > 0) {
    const entry = pending.pop();
    if (!entry || ++count > 128 || entry.depth > 8) return false;
    const { node, depth, allowPreference } = entry;
    if (!node || typeof node !== "object" || Array.isArray(node)) return false;
    const expression = node as Record<string, unknown>;
    if (
      Object.keys(expression).some((key) => !["operator", "criterion_id", "children"].includes(key))
    )
      return false;
    const children = expression.children === undefined ? [] : expression.children;
    if (!Array.isArray(children) || children.length > 32) return false;
    if (expression.operator === "criterion") {
      if (typeof expression.criterion_id !== "string" || children.length > 0) return false;
      const criterion = criteria.get(expression.criterion_id);
      if (
        !criterion ||
        (!allowPreference && (criterion.required === false || criterion.modality === "should"))
      )
        return false;
      referenced.add(criterion.id);
    } else {
      if (
        !["all_of", "any_of", "not"].includes(String(expression.operator)) ||
        expression.criterion_id != null ||
        children.length === 0 ||
        (expression.operator === "not" && children.length !== 1)
      )
        return false;
      for (const child of children)
        pending.push({
          node: child,
          depth: depth + 1,
          allowPreference: allowPreference && expression.operator === "all_of",
        });
    }
  }
  return referenced.size === criteria.size;
}
