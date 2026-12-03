import type { CriteriaGroupItemViewModel } from "./criteriaAst";

function canonicalDecimal(raw: string): string {
  const [integer = "0", fraction = ""] = raw.replace(",", ".").split(".");
  const decimal = fraction.replace(/0+$/, "");
  return `${integer.replace(/^0+(?=\d)/, "")}${decimal ? `.${decimal}` : ""}`;
}

/** Format only known price bounds; preserve operators, exact decimals and all other numbers. */
export function formatCriterionLabel(item: CriteriaGroupItemViewModel): string {
  if (item.chip.field !== "price" || !item.priceBounds) {
    return item.chip.label.replace(/\bhz\b/g, "Hz");
  }
  const amounts = new Set(
    [item.priceBounds.minAmount, item.priceBounds.maxAmount]
      .filter((amount): amount is string => amount !== null)
      .map(canonicalDecimal),
  );
  return item.chip.label.replace(/\d+(?:[.,]\d+)?/g, (raw) => {
    const value = canonicalDecimal(raw);
    if (!amounts.has(value)) return raw;
    const [integer = "0", decimal] = value.split(".");
    return `${integer.replace(/\B(?=(\d{3})+(?!\d))/g, ".")}${decimal ? `,${decimal}` : ""}`;
  });
}
