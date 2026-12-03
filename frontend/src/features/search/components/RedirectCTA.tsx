import { ActivityIndicator, Text, View } from "react-native";

import type { LinkResolution } from "@/api";
import { HehIcon } from "@/components/HehIcon";
import { SEARCH_METRICS, useHehTheme } from "@/theme";

import { SpringPressable } from "./SearchSurface";

export interface RedirectCTAProps {
  readonly onEditQuery?: () => void;
  readonly onRemoveCriterion?: (id: string) => void;
  readonly warnings?: readonly string[];
  readonly resolution: LinkResolution;
  readonly ctaLabel: string;
  readonly disabled: boolean;
  readonly isBusy: boolean;
  readonly isOpeningExternal?: boolean;
  readonly externalOpenError: string | null;
  readonly onPressOpenExternal: () => void;
}

/**
 * Build honest monochrome bucket summary metadata without ever emitting fake
 * "Filtre uygulandı" labels for `WEB_VERIFIED_PENDING_MOBILE` filters.
 */
export function buildRedirectBreakdown(resolution: LinkResolution): {
  readonly appliedLabel: string;
  readonly queryOnlyLabel: string;
  readonly unsupportedLabel: string;
  readonly hasPartialWarning: boolean;
  readonly unsupportedNames: readonly string[];
  readonly queryOnlyNames: readonly string[];
} {
  const applied = resolution.applied_filters ?? [];
  const queryOnly = resolution.query_only ?? [];
  const unsupported = resolution.unsupported ?? [];

  const dualVerifiedCount = applied.filter((item) => item.status === "FILTER_VERIFIED").length;
  const appliedLabel =
    applied.length === 0
      ? "Filtre: 0"
      : dualVerifiedCount === applied.length
        ? `Filtre uygulandı: ${dualVerifiedCount}`
        : `Web doğrulandı: ${applied.length}`;

  const queryOnlyLabel = `Metinde: ${queryOnly.length}`;
  const unsupportedLabel = `Uygulanamadı: ${unsupported.length}`;

  return {
    appliedLabel,
    queryOnlyLabel,
    unsupportedLabel,
    hasPartialWarning:
      resolution.warning_level === "partial" ||
      resolution.warning_level === "critical" ||
      unsupported.length > 0 ||
      queryOnly.length > 0,
    unsupportedNames: unsupported.map((item) => item.label),
    queryOnlyNames: queryOnly.map((item) => item.label),
  };
}

export function RedirectCTA({
  onEditQuery,
  resolution,
  ctaLabel,
  disabled,
  isBusy,
  isOpeningExternal = false,
  externalOpenError,
  onPressOpenExternal,
}: RedirectCTAProps) {
  const { palette, typography } = useHehTheme();
  const needsClarification = resolution.guidance?.state === "clarify";
  const ctaDisabled = isBusy || isOpeningExternal || (needsClarification ? !onEditQuery : disabled);

  return (
    <View style={{ width: "100%", marginTop: "auto", gap: 8 }} testID="redirect-cta-section">
      {externalOpenError ? (
        <Text
          selectable
          accessibilityLiveRegion="polite"
          testID="external-open-error"
          style={{ color: palette.textPrimary, fontSize: 12, lineHeight: 18 }}
        >
          {resolution.guidance?.state === "clarify"
            ? externalOpenError
            : `${externalOpenError} Bağlantı (seçip kopyalayabilirsin): ${resolution.url}`}
        </Text>
      ) : null}

      <SpringPressable
        accessibilityRole="button"
        accessibilityLabel={needsClarification ? "Aramanı düzenle" : ctaLabel}
        accessibilityHint={
          needsClarification
            ? "Mevcut arama metnini koruyarak düzenlemeye döner"
            : "Trendyol aramasını yeni pencerede açar"
        }
        accessibilityState={{ disabled: ctaDisabled, busy: isOpeningExternal }}
        disabled={ctaDisabled}
        onPress={needsClarification ? onEditQuery : onPressOpenExternal}
        pressScale={0.985}
        pressOpacity={0.9}
        testID={needsClarification ? "clarification-edit-query" : "open-trendyol-cta"}
        style={{
          minHeight: SEARCH_METRICS.actionHeight,
          borderRadius: 20,
          borderCurve: "continuous",
          backgroundColor: ctaDisabled ? palette.ctaDisabledBackground : palette.ctaBackground,
          flexDirection: "row",
          alignItems: "center",
          justifyContent: "center",
          gap: 10,
          paddingHorizontal: 20,
          paddingVertical: 14,
        }}
      >
        {isOpeningExternal ? (
          <ActivityIndicator color={palette.ctaDisabledText} size="small" />
        ) : (
          <HehIcon
            name={needsClarification ? "edit" : "external"}
            size={22}
            color={ctaDisabled ? palette.ctaDisabledText : palette.ctaText}
          />
        )}
        <Text
          style={{
            ...typography.button,
            flexShrink: 1,
            textAlign: "center",
            letterSpacing: -0.25,
            fontWeight: "600",
            color: ctaDisabled ? palette.ctaDisabledText : palette.ctaText,
          }}
        >
          {needsClarification
            ? "Aramanı düzenle"
            : isOpeningExternal
              ? "Açılıyor..."
              : "Trendyol’da Göster"}
        </Text>
      </SpringPressable>
    </View>
  );
}
