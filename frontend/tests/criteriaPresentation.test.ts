import { formatCriterionLabel } from "../src/features/search/criteriaPresentation";
import type { CriteriaGroupItemViewModel } from "../src/features/search/criteriaAst";

it.each<[string, string | null, string | null, string]>([
  ["5000-10000 TL", "5000", "10000", "5.000-10.000 TL"],
  ["≤ 12345.0670 TL", null, "12345.0670", "≤ 12.345,067 TL"],
  ["2026 bütçesi 5000 TL", null, "5000", "2026 bütçesi 5.000 TL"],
  ["En az 999999999999.01 TL", "999999999999.01", null, "En az 999.999.999.999,01 TL"],
])(
  "formats price display without losing operator, decimals or unrelated numbers: %s",
  (label, minAmount, maxAmount, expected) => {
    const item: CriteriaGroupItemViewModel = {
      chip: {
        criterionId: "price",
        field: "price",
        operator: "eq",
        label,
        status: "QUERY_ONLY",
        visualStatus: "query_only",
        badgeLabel: "Metinde",
        reason: "test",
      },
      orOptions: [],
      priceBounds: { minAmount, maxAmount },
    };
    expect(formatCriterionLabel(item)).toBe(expected);
    expect(item.chip.label).toBe(label);
  },
);
