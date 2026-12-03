import appConfig from "../app.config";
import type { SearchIntentV2Output } from "../src/api";
import {
  buildCriteriaGroupViewModels,
  type CriteriaChipViewModel,
} from "../src/features/search/criteriaAst";

describe("W17 pilot readiness", () => {
  it("omits unused biometric, legacy storage, and overlay permissions", () => {
    expect(appConfig.android?.blockedPermissions).toEqual(
      expect.arrayContaining([
        "android.permission.READ_EXTERNAL_STORAGE",
        "android.permission.WRITE_EXTERNAL_STORAGE",
        "android.permission.SYSTEM_ALERT_WINDOW",
      ]),
    );
    expect(appConfig.plugins).toContainEqual(["expo-secure-store", { faceIDPermission: false }]);
  });

  it("configures distinct bundled light/dark icons without changing installed-app identity", () => {
    expect(appConfig.name).toBe("HeH");
    expect(appConfig.scheme).toBe("heh");
    expect(appConfig.android?.package).toBe("com.heh.app");
    expect(appConfig.ios?.bundleIdentifier).toBe("com.heh.app");
    const icons = appConfig.ios?.icon;
    expect(typeof icons).toBe("object");
    if (!icons || typeof icons === "string") throw new Error("Missing theme icons");
    expect(appConfig.icon).toBe(icons.light);
    expect(icons.light).not.toBe(icons.dark);
    for (const file of [icons.light, icons.dark]) {
      if (!file) throw new Error("Missing icon path");
      expect(file).toMatch(/^\.\/assets\/brand\/.+\.png$/);
    }
  });

  it("keeps unsupported positive prices out of the NOT group", () => {
    const chips: CriteriaChipViewModel[] = [
      {
        criterionId: "price-1",
        field: "price",
        operator: "lte",
        label: "3000 TL altında",
        status: "UNSUPPORTED",
        visualStatus: "unsupported",
        badgeLabel: "Uygulanamadı",
        reason: "Exclusive price cannot be enforced",
      },
      {
        criterionId: "not-1",
        field: "attribute",
        operator: "not_in",
        label: "Deri olmasın",
        status: "UNSUPPORTED",
        visualStatus: "unsupported",
        badgeLabel: "Uygulanamadı",
        reason: "Negative filter unavailable",
      },
    ];
    const groups = buildCriteriaGroupViewModels(chips, null);
    expect(groups.find((g) => g.kind === "all_of")?.items.map((i) => i.chip.criterionId)).toEqual([
      "price-1",
    ]);
    expect(groups.find((g) => g.kind === "not")?.items.map((i) => i.chip.criterionId)).toEqual([
      "not-1",
    ]);
    expect(groups[0]?.items[0]?.chip.status).toBe("UNSUPPORTED");
  });

  it("honors explicit negative polarity even when the operator is not not_in", () => {
    const chip: CriteriaChipViewModel = {
      criterionId: "price-1",
      field: "price",
      operator: "lte",
      label: "Fiyat dışlaması",
      status: "UNSUPPORTED",
      visualStatus: "unsupported",
      badgeLabel: "Uygulanamadı",
      reason: "Negative price",
    };
    const intent: SearchIntentV2Output = {
      schema_version: "2.0.0",
      ontology_version: "1.1.0",
      intent_type: "product_search",
      raw_query: "Fiyat dışlaması",
      normalized_query: "fiyat dışlaması",
      criteria: [
        {
          id: "price-1",
          field: "price",
          operator: "lte",
          value: { min_amount: "0", max_amount: "3000", currency: "TRY" },
          display_label: "Fiyat dışlaması",
          polarity: "negative",
          modality: "must_not",
        },
      ],
    };
    expect(buildCriteriaGroupViewModels([chip], intent)[0]?.kind).toBe("not");
  });
});
