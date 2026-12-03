import { render, screen } from "@testing-library/react-native";
import React from "react";

import cases from "../../tests/fixtures/provider-url-cases.v1.json";
import { CriteriaReviewPanel } from "../src/features/search/components/CriteriaReviewPanel";
import { MockSearchTransport } from "../src/features/search/demoFixtures";
import {
  launchSafeProviderRedirect,
  validateExternalProviderUrl,
} from "../src/features/search/externalRedirect";
import { buildCriteriaViewModels, selectPrimaryCtaLabel } from "../src/features/search/queryHooks";
import { HehThemeProvider } from "../src/theme";

it.each(cases)("matches the shared provider URL contract: $id", ({ url, valid }) => {
  expect(validateExternalProviderUrl(url)).toBe(valid);
});

it("clearly labels query-only and unknown criteria as partial searches", async () => {
  const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  const criterion = parsed.resolution.applied_filters?.[0];
  if (!criterion) throw new Error("Fixture requires a provider criterion");
  const resolution = {
    ...parsed.resolution,
    applied_filters: [],
    unsupported: [],
    query_only: [{ ...criterion, status: "UNKNOWN" as const }],
    warning_level: "partial" as const,
  };
  expect(selectPrimaryCtaLabel(resolution)).toBe("Kısmi aramayı aç");
  expect(
    buildCriteriaViewModels(resolution).some(
      (chip) => chip.status === "UNKNOWN" && chip.badgeLabel === "Arama metninde",
    ),
  ).toBe(true);
});

it("keeps verification metadata in the contract with a neutral minimal handoff", async () => {
  const parsed = await new MockSearchTransport().parseSearch({ text: "3000 altı erkek mont" });
  const resolution = {
    ...parsed.resolution,
    verification_notice:
      "Doğrulanan ölçütler web kanıtına dayanır; mobil uygulama doğrulaması beklenir. Sponsorlu alanlar fiyat aralığı dışında kalabilir.",
  };
  await render(
    <HehThemeProvider initialReduceMotion>
      <CriteriaReviewPanel
        resolution={resolution}
        chips={buildCriteriaViewModels(resolution)}
        summaryText="Web filtresi; mobil kontrol bekliyor"
        ctaLabel={selectPrimaryCtaLabel(resolution)}
        isBusy={false}
        externalOpenError={null}
        onRemoveCriterion={jest.fn()}
        onPressOpenExternal={jest.fn()}
      />
    </HehThemeProvider>,
  );
  expect(screen.queryByTestId("provider-verification-notice")).toBeNull();
  expect(resolution.verification_notice).toContain("mobil uygulama doğrulaması beklenir");
  expect(screen.getByText("Trendyol’da Göster")).toBeTruthy();
  expect(screen.queryByText(/Tüm filtreler uygulandı/)).toBeNull();
});

it("falls back to the same allowlisted HTTPS URL without accepting a custom scheme", async () => {
  const url = "https://www.trendyol.com/sr?wc=118&prc=0-3000";
  const fallback = jest.fn().mockResolvedValue(undefined);
  const result = await launchSafeProviderRedirect(url, {
    canOpenUrl: async () => false,
    openPrimaryUrl: jest.fn(),
    openFallbackUrl: fallback,
  });
  expect(result.target).toBe("fallback_browser");
  expect(fallback).toHaveBeenCalledWith(url);
  const blocked = await launchSafeProviderRedirect("trendyol://sr?wc=118", {
    openFallbackUrl: fallback,
  });
  expect(blocked.target).toBe("blocked");
  expect(fallback).toHaveBeenCalledTimes(1);
});
