import { useState } from "react";
import {
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextStyle,
} from "react-native";

import type { LinkResolution } from "@/api";
import { HehIcon, type HehIconName } from "@/components/HehIcon";
import { useHehTheme } from "@/theme";

import {
  buildCriteriaGroupViewModels,
  parseTurkishPriceDraft,
  type CriteriaChipViewModel,
  type CriteriaGroupItemViewModel,
  type CriteriaGroupViewModel,
} from "../criteriaAst";
import { RedirectCTA } from "./RedirectCTA";
import {
  AnimatedCollapse,
  EditorialHeadline,
  Reveal,
  SpringPressable,
  WEB_CARD_BLUR,
  WEB_GLASS_BLUR,
  visuallyHidden,
} from "./SearchSurface";

export interface CriteriaReviewProps {
  readonly resolution: LinkResolution;
  readonly chips: readonly CriteriaChipViewModel[];
  readonly groups?: readonly CriteriaGroupViewModel[];
  readonly summaryText: string;
  readonly ctaLabel: string;
  readonly rawQuery?: string | null;
  readonly isBusy: boolean;
  readonly isOpeningExternal?: boolean;
  readonly resolveError?: string | null;
  readonly externalOpenError: string | null;
  readonly warnings?: readonly string[];
  readonly canRestore?: boolean;
  readonly onRemoveCriterion: (criterionId: string) => void;
  readonly onRemoveOrOption?: (criterionId: string, optionKey: string) => void;
  readonly onUpdatePriceRange?: (
    criterionId: string,
    minAmount: string | null,
    maxAmount: string | null,
  ) => void;
  readonly onRestoreLast?: () => void;
  readonly onEditQuery?: () => void;
  readonly onPressOpenExternal: () => void;
}

const WEB_NO_OUTLINE: TextStyle | undefined =
  Platform.OS === "web" ? ({ outlineStyle: "none" } as unknown as TextStyle) : undefined;

const COLOR_SWATCH_MAP: readonly (readonly [string, string])[] = [
  ["siyah", "#141414"],
  ["beyaz", "#FFFFFF"],
  ["lacivert", "#1D3557"],
  ["mavi", "#2563EB"],
  ["kırmızı", "#DC2626"],
  ["yeşil", "#16A34A"],
  ["bej", "#D6C7B2"],
  ["kahverengi", "#7C4A2D"],
  ["gri", "#737373"],
  ["antrasit", "#374151"],
  ["füme", "#4B5563"],
  ["pembe", "#EC4899"],
  ["mor", "#7C3AED"],
  ["sarı", "#EAB308"],
  ["turuncu", "#EA580C"],
  ["bordo", "#7F1D1D"],
  ["ekru", "#F5F0E6"],
  ["haki", "#5B6342"],
];

function resolveColorSwatches(label: string, fallback: string): readonly string[] {
  const lowered = label.toLocaleLowerCase("tr");
  const matches = COLOR_SWATCH_MAP.filter(([token]) => lowered.includes(token)).map(
    ([, hex]) => hex,
  );
  return matches.length > 0 ? matches.slice(0, 3) : [fallback];
}

function simplifyWarning(raw: string): string {
  const lowered = raw.toLocaleLowerCase("tr");
  if (lowered.includes("ölçütü belirgin değil") || lowered.includes("genel metin araması")) {
    return "Tam filtre bulunamadı, yazdığın gibi aranacak.";
  }
  if (lowered.includes("bölümü çözümlenemedi")) {
    return "Anlaşılmayan kelimeler yazı olarak aranacak.";
  }
  if (lowered.includes("çözümlenemeyen mantık")) {
    return "Bu ifade tek başına filtreye çevrilemedi.";
  }
  if (lowered.includes("çok fazla ölçüt")) {
    return "Çok fazla kriter var; biraz kısaltabilirsin.";
  }
  return raw;
}

function resolveCriterionIcon(chip: CriteriaChipViewModel): HehIconName {
  switch (chip.field) {
    case "price":
      return "coins";
    case "size":
      return "ruler";
    case "brand":
      return "tag";
    case "category": {
      const lowered = chip.label.toLocaleLowerCase("tr");
      if (lowered.includes("ayakkab") || lowered.includes("bot") || lowered.includes("sneaker")) {
        return "shoe";
      }
      if (lowered.includes("kulak")) {
        return "headphones";
      }
      return "shirt";
    }
    default:
      return "sparkles";
  }
}

/**
 * Monochrome AST-group-aware CriteriaReview component (`D23` / `SCREEN-04`).
 * Preserves `all_of`, `any_of` (`VEYA` options), and `not` exclusion groups cleanly without flattening,
 * renders inline price edits + single-tap removal -> `/resolve`, undo restore, and delegates explicit handoff to `RedirectCTA`.
 */
export function CriteriaReview({
  resolution,
  chips,
  groups,
  summaryText,
  ctaLabel,
  rawQuery,
  isBusy,
  isOpeningExternal = false,
  resolveError = null,
  externalOpenError,
  warnings = [],
  canRestore = false,
  onRemoveCriterion,
  onRemoveOrOption,
  onUpdatePriceRange,
  onRestoreLast,
  onEditQuery,
  onPressOpenExternal,
}: CriteriaReviewProps) {
  const { palette, shadows, isDark, layout, typography, spacing, radius, touchTarget, hitSlop } =
    useHehTheme();

  const [prevResolutionUrl, setPrevResolutionUrl] = useState(resolution.url);
  const [editingPriceId, setEditingPriceId] = useState<string | null>(null);
  const [minDraft, setMinDraft] = useState("");
  const [maxDraft, setMaxDraft] = useState("");
  const [priceDraftError, setPriceDraftError] = useState<string | null>(null);

  if (
    resolution.url !== prevResolutionUrl ||
    (editingPriceId !== null && !chips.some((chip) => chip.criterionId === editingPriceId))
  ) {
    if (resolution.url !== prevResolutionUrl) {
      setPrevResolutionUrl(resolution.url);
    }
    if (editingPriceId !== null) {
      setEditingPriceId(null);
      setMinDraft("");
      setMaxDraft("");
      setPriceDraftError(null);
    }
  }

  const renderedGroups = groups ?? buildCriteriaGroupViewModels(chips, null);
  const hasZeroCriteria = chips.length === 0;
  const hasNotOrUnsupportedGroup = renderedGroups.some((g) => g.kind === "not");
  const ctaDisabled = isBusy || hasZeroCriteria;
  const normalizedRawQuery = rawQuery?.trim().toLocaleLowerCase("tr").replace(/\s+/g, " ") ?? "";
  const singleChipLabel =
    chips.length === 1
      ? (chips[0]?.label.trim().toLocaleLowerCase("tr").replace(/\s+/g, " ") ?? "")
      : "";
  const firstChip = chips[0];
  const isDuplicateFallbackQuery =
    Boolean(normalizedRawQuery) &&
    chips.length === 1 &&
    firstChip !== undefined &&
    (singleChipLabel === normalizedRawQuery ||
      firstChip.field === "unparsed" ||
      (firstChip.status === "QUERY_ONLY" && firstChip.criterionId.includes("query")));
  const showQueryContextPill = Boolean(rawQuery?.trim()) && !isDuplicateFallbackQuery;

  const openPriceEditor = (item: CriteriaGroupItemViewModel): void => {
    setEditingPriceId(item.chip.criterionId);
    setMinDraft(item.priceBounds?.minAmount ?? "");
    setMaxDraft(item.priceBounds?.maxAmount ?? "");
    setPriceDraftError(null);
  };

  const submitPriceEditor = (criterionId: string): void => {
    const minTrimmed = minDraft.trim();
    const maxTrimmed = maxDraft.trim();
    const parsedMin = minTrimmed ? parseTurkishPriceDraft(minTrimmed) : null;
    const parsedMax = maxTrimmed ? parseTurkishPriceDraft(maxTrimmed) : null;

    if ((minTrimmed && parsedMin === null) || (maxTrimmed && parsedMax === null)) {
      setPriceDraftError("Geçerli sayısal bir TL tutarı gir.");
      return;
    }
    if (parsedMin === null && parsedMax === null) {
      setPriceDraftError("En az alt veya üst fiyat sınırı yaz.");
      return;
    }
    if (parsedMin !== null && parsedMax !== null && Number(parsedMin) > Number(parsedMax)) {
      setPriceDraftError("En az tutar, en çok tutardan büyük olamaz.");
      return;
    }

    setPriceDraftError(null);
    setEditingPriceId(null);
    onUpdatePriceRange?.(criterionId, parsedMin, parsedMax);
  };

  const renderPriceEditor = (chip: CriteriaChipViewModel) => (
    <View
      style={[
        styles.priceEditorCard,
        {
          gap: spacing.xs,
          borderRadius: 16,
          borderWidth: 1,
          borderColor: palette.hairlineRim,
          backgroundColor: palette.surfaceElevated,
          padding: 12,
        },
      ]}
      testID={`price-editor-${chip.criterionId}`}
    >
      <View style={[styles.priceInputsRow, { gap: spacing.xs }]}>
        <TextInput
          accessibilityLabel="En az fiyat TL"
          keyboardType="decimal-pad"
          onChangeText={setMinDraft}
          placeholder="En az TL"
          placeholderTextColor={palette.textMuted}
          style={[
            typography.caption,
            styles.priceInput,
            WEB_NO_OUTLINE,
            {
              minHeight: touchTarget.iosMinimum,
              borderRadius: 12,
              borderWidth: 1,
              borderColor: palette.hairlineRim,
              backgroundColor: palette.surfaceMuted,
              color: palette.textPrimary,
              paddingHorizontal: spacing.sm,
            },
          ]}
          testID={`price-min-input-${chip.criterionId}`}
          value={minDraft}
        />
        <TextInput
          accessibilityLabel="En çok fiyat TL"
          keyboardType="decimal-pad"
          onChangeText={setMaxDraft}
          placeholder="En çok TL"
          placeholderTextColor={palette.textMuted}
          style={[
            typography.caption,
            styles.priceInput,
            WEB_NO_OUTLINE,
            {
              minHeight: touchTarget.iosMinimum,
              borderRadius: 12,
              borderWidth: 1,
              borderColor: palette.hairlineRim,
              backgroundColor: palette.surfaceMuted,
              color: palette.textPrimary,
              paddingHorizontal: spacing.sm,
            },
          ]}
          testID={`price-max-input-${chip.criterionId}`}
          value={maxDraft}
        />
      </View>
      {priceDraftError ? (
        <Text
          accessibilityLiveRegion="polite"
          maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
          style={[typography.caption, { color: palette.textSecondary }]}
          testID={`price-draft-error-${chip.criterionId}`}
        >
          {priceDraftError}
        </Text>
      ) : null}
      <View style={[styles.priceActionsRow, { gap: spacing.xs }]}>
        <SpringPressable
          accessibilityLabel="Fiyatı Uygula"
          accessibilityRole="button"
          disabled={isBusy}
          hitSlop={hitSlop}
          onPress={() => submitPriceEditor(chip.criterionId)}
          pressScale={0.96}
          pressOpacity={0.9}
          style={[
            styles.priceActionBtn,
            shadows.pillAction,
            {
              minHeight: touchTarget.iosMinimum,
              borderRadius: radius.pill,
              backgroundColor: palette.ctaBackground,
              paddingHorizontal: spacing.md,
            },
          ]}
          testID={`price-apply-${chip.criterionId}`}
        >
          <Text
            maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
            style={[typography.badge, { color: palette.ctaText }]}
          >
            Uygula
          </Text>
        </SpringPressable>
        <SpringPressable
          accessibilityLabel="Fiyat düzenlemesini iptal et"
          accessibilityRole="button"
          hitSlop={hitSlop}
          onPress={() => {
            setEditingPriceId(null);
            setPriceDraftError(null);
          }}
          pressScale={0.96}
          pressOpacity={0.86}
          style={[
            styles.priceActionBtn,
            {
              minHeight: touchTarget.iosMinimum,
              borderRadius: radius.pill,
              borderWidth: 1,
              borderColor: palette.hairlineRim,
              backgroundColor: palette.surfaceMuted,
              paddingHorizontal: spacing.md,
            },
          ]}
          testID={`price-cancel-${chip.criterionId}`}
        >
          <Text
            maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
            style={[typography.badge, { color: palette.textPrimary }]}
          >
            Vazgeç
          </Text>
        </SpringPressable>
      </View>
    </View>
  );

  const renderUnsupportedRow = (item: CriteriaGroupItemViewModel) => {
    const { chip } = item;
    const isEditingThisPrice = editingPriceId === chip.criterionId;

    return (
      <View
        key={chip.criterionId}
        style={[
          styles.unsupportedRow,
          {
            borderRadius: 20,
            borderWidth: 1,
            borderStyle: "dashed",
            borderColor: palette.borderControl,
            backgroundColor: palette.rowTintedOverlay,
            paddingLeft: 14,
            paddingRight: 6,
            paddingVertical: 8,
            gap: 6,
          },
        ]}
        testID={`criterion-chip-${chip.criterionId}`}
      >
        <View style={styles.unsupportedTopRow}>
          <HehIcon
            name={resolveCriterionIcon(chip)}
            size={17}
            color={palette.textSecondary}
            strokeWidth={1.5}
          />
          <Text
            maxFontSizeMultiplier={typography.bodyMedium.maxFontSizeMultiplier}
            style={{
              color: palette.textPrimary,
              fontSize: 15,
              lineHeight: 20,
              fontWeight: "500",
              flexShrink: 1,
            }}
          >
            {chip.label}
          </Text>
          <View
            style={[
              styles.unsupportedBadgePill,
              { backgroundColor: palette.surfaceMuted, borderColor: palette.hairlineRim },
            ]}
          >
            <Text
              maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
              style={{ color: palette.textSecondary, fontSize: 10, fontWeight: "500" }}
              testID={`criterion-badge-${chip.criterionId}`}
            >
              {chip.badgeLabel}
            </Text>
            {chip.operator === "not_in" ? (
              <Text
                maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
                style={{ color: palette.textMuted, fontSize: 10, fontWeight: "500" }}
                testID={`criterion-not-tag-${chip.criterionId}`}
              >
                · HARİÇ
              </Text>
            ) : null}
          </View>
          <View style={styles.chipActionsEnd}>
            {chip.field === "price" && onUpdatePriceRange && !isEditingThisPrice ? (
              <Pressable
                accessibilityLabel="Fiyatı Düzenle"
                accessibilityRole="button"
                disabled={isBusy}
                hitSlop={hitSlop}
                onPress={() => openPriceEditor(item)}
                style={({ pressed }) => [styles.compactIconBtn, { opacity: pressed ? 0.5 : 1 }]}
                testID={`edit-price-${chip.criterionId}`}
              >
                <HehIcon name="settings" size={15} color={palette.textSecondary} />
              </Pressable>
            ) : null}
            <Pressable
              accessibilityLabel={`${chip.label} kriterini kaldır`}
              accessibilityRole="button"
              disabled={isBusy}
              hitSlop={hitSlop}
              onPress={() => onRemoveCriterion(chip.criterionId)}
              style={({ pressed }) => [styles.compactIconBtn, { opacity: pressed ? 0.5 : 1 }]}
              testID={`remove-criterion-${chip.criterionId}`}
            >
              <HehIcon name="close" size={16} color={palette.textSecondary} />
            </Pressable>
          </View>
        </View>

        <AnimatedCollapse expanded={isEditingThisPrice} maxHeight={185}>
          {renderPriceEditor(chip)}
        </AnimatedCollapse>
      </View>
    );
  };

  const renderOrGroupCard = (item: CriteriaGroupItemViewModel) => {
    const { chip, orOptions } = item;
    const swatches =
      chip.field === "color" ? resolveColorSwatches(chip.label, palette.textSecondary) : [];
    return (
      <View
        key={chip.criterionId}
        style={[
          styles.chipCard,
          styles.chipCardFull,
          {
            borderRadius: 22,
            borderWidth: 1,
            borderColor: palette.hairlineRim,
            backgroundColor: palette.surfaceElevated,
            paddingLeft: 16,
            paddingRight: 8,
            paddingVertical: 12,
            gap: 10,
          },
        ]}
        testID={`criterion-chip-${chip.criterionId}`}
      >
        <View style={styles.orHeaderRow}>
          <View style={styles.chipTitleGroup}>
            {chip.field === "color" ? (
              <View style={styles.swatchStack}>
                {swatches.map((hex, swatchIdx) => (
                  <View
                    key={`${hex}-${swatchIdx}`}
                    style={{
                      width: 18,
                      height: 18,
                      borderRadius: 9,
                      backgroundColor: hex,
                      marginLeft: swatchIdx > 0 ? -6 : 0,
                      borderWidth: 1,
                      borderColor: isDark ? "rgba(236, 223, 198, 0.30)" : "rgba(26, 34, 56, 0.18)",
                    }}
                  />
                ))}
              </View>
            ) : (
              <HehIcon
                name={resolveCriterionIcon(chip)}
                size={18}
                color={palette.textSecondary}
                strokeWidth={1.5}
              />
            )}
            <Text
              maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
              style={{
                color: palette.textSecondary,
                fontSize: 12,
                fontWeight: "600",
                letterSpacing: 0.2,
                flexShrink: 1,
              }}
            >
              {chip.label}
            </Text>
          </View>
          <Pressable
            accessibilityLabel={`${chip.label} kriterini kaldır`}
            accessibilityRole="button"
            disabled={isBusy}
            hitSlop={hitSlop}
            onPress={() => onRemoveCriterion(chip.criterionId)}
            style={({ pressed }) => [styles.compactIconBtn, { opacity: pressed ? 0.5 : 1 }]}
            testID={`remove-criterion-${chip.criterionId}`}
          >
            <HehIcon name="close" size={16} color={palette.textSecondary} />
          </Pressable>
        </View>

        {orOptions.length >= 2 && onRemoveOrOption ? (
          <View
            style={[styles.orOptionsRow, { gap: spacing.xs, paddingRight: 6 }]}
            testID={`criterion-or-options-${chip.criterionId}`}
          >
            {orOptions.map((opt, idx) => (
              <View key={opt.key} style={[styles.orOptionCluster, { gap: spacing.xs }]}>
                <SpringPressable
                  accessibilityHint="Bu seçeneği VEYA grubundan çıkarır"
                  accessibilityLabel={`${opt.label} seçeneğini çıkar`}
                  accessibilityRole="button"
                  disabled={isBusy}
                  hitSlop={hitSlop}
                  onPress={() => onRemoveOrOption(chip.criterionId, opt.key)}
                  pressScale={0.95}
                  pressOpacity={0.86}
                  style={[
                    styles.orOptionPill,
                    shadows.glass,
                    {
                      minHeight: touchTarget.iosMinimum,
                      borderRadius: radius.pill,
                      borderWidth: 1,
                      borderColor: palette.hairlineRim,
                      backgroundColor: palette.surfaceMuted,
                      paddingHorizontal: 14,
                      gap: spacing.xs,
                    },
                  ]}
                  testID={`remove-or-option-${chip.criterionId}-${opt.key}`}
                >
                  <Text
                    maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
                    style={[typography.chip, { color: palette.textPrimary }]}
                  >
                    {opt.label}
                  </Text>
                  <HehIcon name="close" size={13} color={palette.textSecondary} />
                </SpringPressable>
                {idx < orOptions.length - 1 ? (
                  <Text
                    maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
                    style={[typography.badge, { color: palette.textMuted, fontSize: 10 }]}
                  >
                    VEYA
                  </Text>
                ) : null}
              </View>
            ))}
          </View>
        ) : null}

        <View
          style={
            chip.status === "WEB_VERIFIED_PENDING_MOBILE" || chip.status === "FILTER_VERIFIED"
              ? visuallyHidden
              : [styles.badgeRow, { gap: spacing.xs, paddingRight: 6 }]
          }
        >
          <Text
            maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
            style={[
              typography.badge,
              { color: palette.textSecondary, fontSize: 11, lineHeight: 15, fontWeight: "500" },
            ]}
            testID={`criterion-badge-${chip.criterionId}`}
          >
            {chip.badgeLabel}
          </Text>
          <Text
            maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
            style={[
              typography.badge,
              { color: palette.textMuted, fontSize: 11, lineHeight: 15, fontWeight: "500" },
            ]}
            testID={`criterion-or-tag-${chip.criterionId}`}
          >
            · VEYA
          </Text>
        </View>
      </View>
    );
  };

  const renderPositiveChipCard = (item: CriteriaGroupItemViewModel) => {
    const { chip } = item;
    const isEditingThisPrice = editingPriceId === chip.criterionId;
    const showStatusRow =
      chip.status !== "WEB_VERIFIED_PENDING_MOBILE" && chip.status !== "FILTER_VERIFIED";
    const swatches =
      chip.field === "color" ? resolveColorSwatches(chip.label, palette.textSecondary) : [];

    return (
      <View
        key={chip.criterionId}
        style={[
          styles.chipCard,
          styles.chipCardFull,
          {
            borderRadius: isEditingThisPrice ? 22 : 24,
            borderWidth: 1,
            borderColor: palette.hairlineRim,
            backgroundColor: isEditingThisPrice ? palette.surfaceElevated : palette.surfaceMuted,
            paddingLeft: 16,
            paddingRight: 6,
            paddingBottom: showStatusRow ? 12 : 0,
            gap: spacing.xs,
          },
        ]}
        testID={`criterion-chip-${chip.criterionId}`}
      >
        <View style={styles.chipHeader}>
          <View style={styles.chipTitleGroup}>
            {chip.field === "color" ? (
              <View style={styles.swatchStack}>
                {swatches.map((hex, swatchIdx) => (
                  <View
                    key={`${hex}-${swatchIdx}`}
                    style={{
                      width: 22,
                      height: 22,
                      borderRadius: 11,
                      backgroundColor: hex,
                      marginLeft: swatchIdx > 0 ? -7 : 0,
                      borderWidth: 1,
                      borderColor: isDark ? "rgba(236, 223, 198, 0.30)" : "rgba(26, 34, 56, 0.18)",
                    }}
                  />
                ))}
              </View>
            ) : (
              <HehIcon
                name={resolveCriterionIcon(chip)}
                size={23}
                color={palette.textPrimary}
                strokeWidth={1.55}
              />
            )}
            <Text
              maxFontSizeMultiplier={typography.bodyMedium.maxFontSizeMultiplier}
              style={[
                typography.bodyMedium,
                {
                  color: palette.textPrimary,
                  flexShrink: 1,
                  fontSize: 19,
                  lineHeight: 26,
                  fontWeight: "500",
                  letterSpacing: -0.4,
                },
              ]}
            >
              {chip.label}
            </Text>
          </View>

          <View style={styles.chipActions}>
            {chip.field === "price" && onUpdatePriceRange && !isEditingThisPrice ? (
              <Pressable
                accessibilityLabel="Fiyatı Düzenle"
                accessibilityRole="button"
                disabled={isBusy}
                hitSlop={hitSlop}
                onPress={() => openPriceEditor(item)}
                style={({ pressed }) => [
                  styles.actionIconBtn,
                  { minHeight: touchTarget.iosMinimum, minWidth: 40, opacity: pressed ? 0.5 : 1 },
                ]}
                testID={`edit-price-${chip.criterionId}`}
              >
                <HehIcon name="settings" size={16} color={palette.textSecondary} />
              </Pressable>
            ) : null}
            <Pressable
              accessibilityLabel={`${chip.label} kriterini kaldır`}
              accessibilityRole="button"
              disabled={isBusy}
              hitSlop={hitSlop}
              onPress={() => onRemoveCriterion(chip.criterionId)}
              style={({ pressed }) => [
                styles.removeButton,
                { minWidth: 44, minHeight: 56, opacity: pressed ? 0.5 : 1 },
              ]}
              testID={`remove-criterion-${chip.criterionId}`}
            >
              <HehIcon name="close" size={18} color={palette.textSecondary} />
            </Pressable>
          </View>
        </View>

        <View
          style={
            !showStatusRow
              ? visuallyHidden
              : [styles.badgeRow, { gap: spacing.xs, paddingRight: 10 }]
          }
        >
          <Text
            maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
            style={[
              typography.badge,
              { color: palette.textSecondary, fontSize: 11, lineHeight: 15, fontWeight: "500" },
            ]}
            testID={`criterion-badge-${chip.criterionId}`}
          >
            {chip.badgeLabel}
          </Text>
        </View>

        <AnimatedCollapse expanded={isEditingThisPrice} maxHeight={185}>
          {renderPriceEditor(chip)}
        </AnimatedCollapse>
      </View>
    );
  };

  return (
    <View
      style={[styles.container, { gap: spacing.sm, paddingTop: layout.isShortHeight ? 8 : 12 }]}
      testID="criteria-review-panel"
    >
      <View pointerEvents="none" style={visuallyHidden}>
        <Text
          accessibilityRole="header"
          maxFontSizeMultiplier={typography.heroTitle.maxFontSizeMultiplier}
        >
          Şunu mu arıyorsun?
        </Text>
        <Text
          maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
          testID="criteria-summary-text"
        >
          {summaryText}
        </Text>
      </View>

      <View style={styles.criteriaCenterStage}>
        <EditorialHeadline
          leading="Bulunan"
          accent="kriterler"
          style={layout.isShortHeight ? { marginBottom: 0 } : { marginBottom: 2 }}
        />

        {showQueryContextPill && rawQuery ? (
          <SpringPressable
            accessibilityRole={onEditQuery ? "button" : "text"}
            accessibilityLabel={`Aranan ifade: ${rawQuery}`}
            disabled={!onEditQuery}
            onPress={onEditQuery}
            pressScale={0.97}
            pressOpacity={0.86}
            style={[
              styles.queryContextPill,
              shadows.glass,
              WEB_GLASS_BLUR,
              {
                backgroundColor: palette.glassPill,
                borderColor: palette.glassRim,
              },
            ]}
          >
            <Text
              numberOfLines={1}
              style={{ color: palette.textSecondary, fontSize: 13, flexShrink: 1 }}
            >
              {`“${rawQuery}”`}
            </Text>
          </SpringPressable>
        ) : null}

        {resolveError ? (
          <View
            accessibilityLiveRegion="polite"
            style={[
              shadows.glass,
              {
                borderRadius: 18,
                borderWidth: 1,
                borderColor: palette.hairlineRim,
                backgroundColor: palette.glassSurface,
                paddingHorizontal: spacing.sm,
                paddingVertical: spacing.xs,
              },
            ]}
            testID="criteria-resolve-error"
          >
            <Text
              maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
              style={[typography.caption, { color: palette.textSecondary }]}
            >
              {resolveError}
            </Text>
          </View>
        ) : null}

        {warnings.length > 0 && !hasNotOrUnsupportedGroup ? (
          <View
            accessibilityLiveRegion="polite"
            style={[
              shadows.glass,
              WEB_GLASS_BLUR,
              {
                borderRadius: 18,
                borderWidth: 1,
                borderColor: palette.glassRim,
                backgroundColor: palette.glassPill,
                paddingHorizontal: 14,
                paddingVertical: 10,
                flexDirection: "row",
                alignItems: "center",
                gap: 8,
              },
            ]}
            testID="criteria-warnings-box"
          >
            <HehIcon name="info" size={15} color={palette.textSecondary} />
            <View style={{ flex: 1, gap: 2 }}>
              {warnings.map((warn, idx) => (
                <Text
                  key={`${idx}-${warn}`}
                  maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
                  style={[typography.caption, { color: palette.textSecondary, fontSize: 12 }]}
                >
                  {simplifyWarning(warn)}
                </Text>
              ))}
            </View>
          </View>
        ) : null}

        {hasZeroCriteria ? (
          <View
            style={[
              shadows.card,
              WEB_CARD_BLUR,
              {
                borderRadius: radius.card,
                borderWidth: 1,
                borderStyle: "dashed",
                borderColor: palette.borderControl,
                backgroundColor: palette.glassSurface,
                padding: spacing.md,
                gap: spacing.xs,
              },
            ]}
            testID="criteria-empty-state"
          >
            <Text
              maxFontSizeMultiplier={typography.body.maxFontSizeMultiplier}
              style={[typography.body, { color: palette.textSecondary }]}
            >
              Hiç kriter kalmadı. Geri al veya yeni arama yaz.
            </Text>
          </View>
        ) : (
          <View
            style={[
              styles.criteriaCard,
              shadows.card,
              WEB_CARD_BLUR,
              {
                borderRadius: radius.cardLg,
                borderWidth: 1,
                borderColor: palette.glassRim,
                backgroundColor: palette.glassSurface,
                padding: 14,
              },
            ]}
          >
            <View style={[styles.chipList, { gap: 12 }]}>
              {renderedGroups.map((group) => (
                <View
                  key={group.groupId}
                  style={[
                    styles.groupSection,
                    group.kind === "not" ? { gap: 8, paddingTop: 6 } : { gap: 12 },
                  ]}
                  testID={
                    group.kind === "not"
                      ? "criteria-group-not"
                      : group.kind === "any_of"
                        ? `criteria-group-any-of-${group.groupId}`
                        : "criteria-group-all-of"
                  }
                >
                  {group.kind === "not" ? (
                    <Text
                      accessibilityRole="header"
                      maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
                      style={[
                        typography.badge,
                        {
                          color: palette.textSecondary,
                          fontSize: 12,
                          fontWeight: "600",
                          letterSpacing: -0.1,
                          paddingHorizontal: 4,
                        },
                      ]}
                    >
                      {group.title}
                    </Text>
                  ) : (
                    <View pointerEvents="none" style={visuallyHidden}>
                      <Text accessibilityRole="header">{group.title}</Text>
                    </View>
                  )}

                  {group.items.map((item, idx) => (
                    <Reveal
                      key={item.chip.criterionId}
                      delay={idx * 55}
                      style={{ gap: spacing.xs, width: "100%" }}
                    >
                      {group.kind === "not"
                        ? renderUnsupportedRow(item)
                        : group.kind === "any_of"
                          ? renderOrGroupCard(item)
                          : renderPositiveChipCard(item)}
                      {group.kind === "any_of" && idx < group.items.length - 1 ? (
                        <Text
                          maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
                          style={[
                            typography.badge,
                            { color: palette.textSecondary, textAlign: "center", fontSize: 11 },
                          ]}
                        >
                          VEYA
                        </Text>
                      ) : null}
                    </Reveal>
                  ))}
                </View>
              ))}
            </View>
          </View>
        )}

        {canRestore && onRestoreLast ? (
          <SpringPressable
            accessibilityLabel="Son kaldırılan ölçütü geri al"
            accessibilityRole="button"
            disabled={isBusy}
            hitSlop={hitSlop}
            onPress={onRestoreLast}
            pressScale={0.96}
            pressOpacity={0.86}
            style={[
              styles.ctaButton,
              shadows.glass,
              WEB_GLASS_BLUR,
              {
                minHeight: touchTarget.minimum,
                borderRadius: radius.pill,
                borderWidth: 1,
                borderColor: palette.glassRim,
                backgroundColor: palette.glassPill,
                paddingHorizontal: spacing.md,
              },
            ]}
            testID="restore-criterion-button"
          >
            <Text
              maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
              style={[typography.caption, { color: palette.textPrimary, fontWeight: "500" }]}
            >
              Geri al
            </Text>
          </SpringPressable>
        ) : null}
      </View>

      {resolution.verification_notice.trim() &&
      (hasNotOrUnsupportedGroup || !warnings.includes(resolution.verification_notice)) ? (
        <Text
          testID="provider-verification-notice"
          accessibilityLiveRegion="polite"
          maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
          style={[typography.caption, { color: palette.textSecondary }]}
        >
          {resolution.verification_notice}
        </Text>
      ) : null}

      <RedirectCTA
        ctaLabel={ctaLabel}
        disabled={ctaDisabled}
        externalOpenError={externalOpenError}
        isBusy={isBusy}
        isOpeningExternal={isOpeningExternal}
        onPressOpenExternal={onPressOpenExternal}
        resolution={resolution}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    width: "100%",
    flexGrow: 1,
    flexShrink: 0,
  },
  criteriaCenterStage: {
    width: "100%",
    flexGrow: 1,
    justifyContent: "center",
    gap: 14,
    paddingVertical: 16,
  },
  queryContextPill: {
    alignSelf: "flex-start",
    maxWidth: "100%",
    borderRadius: 9999,
    borderWidth: 1,
    paddingHorizontal: 14,
    paddingVertical: 7,
    marginBottom: 4,
  },
  criteriaCard: {
    width: "100%",
  },
  chipList: {
    width: "100%",
    marginBottom: 0,
  },
  groupSection: {
    width: "100%",
  },
  chipCard: {
    maxWidth: "100%",
  },
  chipCardHug: {
    alignSelf: "flex-start",
  },
  chipCardFull: {
    alignSelf: "stretch",
    width: "100%",
  },
  chipHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  orHeaderRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  chipTitleGroup: {
    flexShrink: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  swatchStack: {
    flexDirection: "row",
    alignItems: "center",
  },
  chipActions: {
    flexDirection: "row",
    alignItems: "center",
  },
  chipActionsEnd: {
    marginLeft: "auto",
    flexDirection: "row",
    alignItems: "center",
  },
  actionIconBtn: {
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 6,
  },
  compactIconBtn: {
    minWidth: 34,
    minHeight: 36,
    alignItems: "center",
    justifyContent: "center",
  },
  removeButton: {
    alignItems: "center",
    justifyContent: "center",
  },
  unsupportedRow: {
    width: "100%",
  },
  unsupportedTopRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  unsupportedBadgePill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    borderRadius: 9999,
    borderWidth: 1,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  orOptionsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
  },
  orOptionCluster: {
    flexDirection: "row",
    alignItems: "center",
  },
  orOptionPill: {
    flexDirection: "row",
    alignItems: "center",
  },
  badgeRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
  },
  priceEditorCard: {
    minWidth: 240,
    marginRight: 8,
    marginBottom: 8,
  },
  priceInputsRow: {
    flexDirection: "row",
    width: "100%",
  },
  priceInput: {
    flex: 1,
    minWidth: 0,
  },
  priceActionsRow: {
    flexDirection: "row",
    alignItems: "center",
  },
  priceActionBtn: {
    alignItems: "center",
    justifyContent: "center",
  },
  ctaButton: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
  },
});
