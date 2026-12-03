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
import { SEARCH_METRICS, useHehTheme } from "@/theme";

import {
  buildCriteriaGroupViewModels,
  parseTurkishPriceDraft,
  type CriteriaChipViewModel,
  type CriteriaGroupItemViewModel,
  type CriteriaGroupViewModel,
} from "../criteriaAst";
import { formatCriterionLabel } from "../criteriaPresentation";
import { UndoAction } from "./UndoAction";
import { RedirectCTA } from "./RedirectCTA";
import {
  AnimatedCollapse,
  Reveal,
  SpringPressable,
  WEB_CARD_BLUR,
  visuallyHidden,
} from "./SearchSurface";

export interface CriteriaReviewProps {
  readonly showFooter?: boolean;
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
  readonly undoMessage?: string | null;
  readonly onRemoveCriterion: (criterionId: string) => void;
  readonly onRemoveOrOption?: (criterionId: string, optionKey: string) => void;
  readonly onUpdatePriceRange?: (
    criterionId: string,
    minAmount: string | null,
    maxAmount: string | null,
  ) => void;
  readonly onRestoreLast?: () => void;
  readonly onEditQuery?: () => void;
  readonly onChooseOption?: (choiceId: string) => void;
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
      if (/mont|ceket|tişört|elbise|gömlek|pantolon/.test(lowered)) return "shirt";
      return lowered.includes("monitör") ||
        lowered.includes("laptop") ||
        lowered.includes("bilgisayar")
        ? "monitor"
        : "bag";
    }
    default:
      return "settings";
  }
}

/**
 * Monochrome AST-group-aware CriteriaReview component (`D23` / `SCREEN-04`).
 * Preserves `all_of`, `any_of` (`VEYA` options), and `not` exclusion groups cleanly without flattening,
 * renders inline price edits + single-tap removal -> `/resolve`, undo restore, and delegates explicit handoff to `RedirectCTA`.
 */
export function CriteriaReview({
  showFooter = true,
  resolution,
  chips,
  groups,
  summaryText,
  ctaLabel,
  isBusy,
  isOpeningExternal = false,
  resolveError = null,
  externalOpenError,
  warnings = [],
  canRestore = false,
  undoMessage,
  onRemoveCriterion,
  onRemoveOrOption,
  onUpdatePriceRange,
  onRestoreLast,
  onEditQuery,
  onChooseOption,
  onPressOpenExternal,
}: CriteriaReviewProps) {
  const { palette, shadows, layout, typography, spacing, radius, touchTarget, hitSlop } =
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

  const renderedGroups = (groups ?? buildCriteriaGroupViewModels(chips, null))
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => item.chip.status !== "UNSUPPORTED"),
    }))
    .filter((group) => group.items.length > 0);
  const needsClarification = resolution.guidance?.state === "clarify";
  const hasZeroCriteria = chips.length === 0;
  const ctaDisabled = isBusy || hasZeroCriteria;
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
              minHeight: touchTarget.minimum,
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
              minHeight: touchTarget.minimum,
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
              minHeight: touchTarget.minimum,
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
              minHeight: touchTarget.minimum,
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

  const renderOrGroupCard = (item: CriteriaGroupItemViewModel) => {
    const { chip, orOptions } = item;
    return (
      <View
        testID={`criterion-chip-${chip.criterionId}`}
        style={{
          alignSelf: "flex-start",
          maxWidth: "100%",
          borderRadius: 24,
          borderCurve: "continuous",
          backgroundColor: palette.surfaceMuted,
          paddingLeft: 10,
          paddingRight: 2,
        }}
      >
        <View
          style={{
            flexDirection: "row",
            flexWrap: "wrap",
            alignItems: "center",
            gap: 4,
            minHeight: 48,
          }}
        >
          {orOptions.length >= 2 ? (
            orOptions.map((option, index) => (
              <View
                key={option.key}
                style={{
                  flexDirection: "row",
                  alignItems: "center",
                  gap: 4,
                  maxWidth: "100%",
                  flexShrink: 1,
                }}
              >
                {index > 0 ? (
                  <Text style={{ color: palette.textSecondary, fontSize: 10 }}>VEYA</Text>
                ) : null}
                <Pressable
                  accessibilityRole={onEditQuery ? "button" : undefined}
                  accessibilityLabel={`${option.label} seçeneğini düzenle`}
                  disabled={isBusy || !onEditQuery}
                  onPress={onEditQuery}
                  style={{ minHeight: 48, justifyContent: "center", flexShrink: 1 }}
                >
                  <Text style={[typography.chip, { color: palette.textPrimary, flexShrink: 1 }]}>
                    {option.label}
                  </Text>
                </Pressable>
                {onRemoveOrOption ? (
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel={`${option.label} seçeneğini çıkar`}
                    testID={`remove-or-option-${chip.criterionId}-${option.key}`}
                    disabled={isBusy}
                    onPress={() => onRemoveOrOption(chip.criterionId, option.key)}
                    style={styles.compactIconBtn}
                  >
                    <HehIcon name="close" size={16} color={palette.textSecondary} />
                  </Pressable>
                ) : null}
              </View>
            ))
          ) : (
            <Text style={[typography.bodyMedium, { color: palette.textPrimary }]}>
              {formatCriterionLabel(item)}
            </Text>
          )}
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`${chip.label} kriterini kaldır`}
            testID={`remove-criterion-${chip.criterionId}`}
            disabled={isBusy}
            onPress={() => onRemoveCriterion(chip.criterionId)}
            style={styles.compactIconBtn}
          >
            <Text
              style={[typography.caption, { color: palette.textSecondary, paddingHorizontal: 8 }]}
            >
              Tümünü kaldır
            </Text>
          </Pressable>
        </View>
        <View style={visuallyHidden}>
          <Text testID={`criterion-badge-${chip.criterionId}`}>{chip.badgeLabel}</Text>
          <Text testID={`criterion-or-tag-${chip.criterionId}`}>VEYA</Text>
        </View>
      </View>
    );
  };

  const renderPositiveChipCard = (item: CriteriaGroupItemViewModel) => {
    const { chip } = item;
    const displayLabel = formatCriterionLabel(item);
    const editing = editingPriceId === chip.criterionId;
    const swatches =
      chip.field === "color" ? resolveColorSwatches(chip.label, palette.textSecondary) : [];
    return (
      <View
        testID={`criterion-chip-${chip.criterionId}`}
        style={{
          alignSelf: "flex-start",
          maxWidth: "100%",
          borderRadius: 24,
          borderCurve: "continuous",
          backgroundColor: palette.surfaceMuted,
          paddingLeft: 16,
          paddingRight: 4,
        }}
      >
        <View
          style={{
            minHeight: SEARCH_METRICS.criterionHeight,
            flexDirection: "row",
            alignItems: "center",
            gap: 10,
          }}
        >
          <View
            style={{ minWidth: 24, height: 24, alignItems: "center", justifyContent: "center" }}
          >
            {chip.field === "color" ? (
              <View style={styles.swatchStack}>
                {swatches.map((hex) => (
                  <View
                    key={hex}
                    style={{
                      width: 20,
                      height: 20,
                      borderRadius: 10,
                      borderWidth: 1,
                      borderColor: palette.borderControl,
                      backgroundColor: hex,
                    }}
                  />
                ))}
              </View>
            ) : (
              <HehIcon name={resolveCriterionIcon(chip)} size={22} color={palette.textPrimary} />
            )}
          </View>
          {chip.field === "price" && onUpdatePriceRange ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Fiyatı Düzenle"
              disabled={isBusy}
              testID={`edit-price-${chip.criterionId}`}
              onPress={() => openPriceEditor(item)}
              style={{ minHeight: 48, justifyContent: "center", flexShrink: 1 }}
            >
              <Text
                style={[
                  typography.bodyMedium,
                  {
                    color: palette.textPrimary,
                    fontSize: typography.chip.fontSize,
                    lineHeight: typography.bodyMedium.lineHeight,
                    flexShrink: 1,
                  },
                ]}
              >
                {displayLabel}
              </Text>
            </Pressable>
          ) : (
            <Pressable
              accessibilityRole={onEditQuery ? "button" : undefined}
              accessibilityLabel={`${displayLabel} kriterini düzenle`}
              disabled={isBusy || !onEditQuery}
              onPress={onEditQuery}
              style={{ minHeight: 48, justifyContent: "center", flexShrink: 1 }}
            >
              <Text
                style={[
                  typography.bodyMedium,
                  {
                    color: palette.textPrimary,
                    fontSize: typography.chip.fontSize,
                    lineHeight: typography.bodyMedium.lineHeight,
                    flexShrink: 1,
                  },
                ]}
              >
                {displayLabel}
              </Text>
            </Pressable>
          )}
          <Pressable
            testID={`remove-criterion-${chip.criterionId}`}
            accessibilityRole="button"
            accessibilityLabel={`${chip.label} kriterini kaldır`}
            disabled={isBusy}
            onPress={() => onRemoveCriterion(chip.criterionId)}
            style={styles.compactIconBtn}
          >
            <HehIcon name="close" size={14} color={palette.textMuted} />
          </Pressable>
        </View>
        <View style={visuallyHidden}>
          <Text testID={`criterion-badge-${chip.criterionId}`}>{chip.badgeLabel}</Text>
        </View>
        {editing ? (
          <View style={{ width: "100%", minWidth: Math.min(240, layout.width - 80) }}>
            <AnimatedCollapse expanded={editing}>{renderPriceEditor(chip)}</AnimatedCollapse>
          </View>
        ) : null}
      </View>
    );
  };

  return (
    <View
      style={[styles.container, { gap: spacing.sm, paddingTop: layout.isShortHeight ? 0 : 20 }]}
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

      <View
        style={[styles.criteriaCenterStage, { paddingVertical: layout.isShortHeight ? 4 : 12 }]}
      >
        {!showFooter && externalOpenError ? (
          <Text
            selectable
            testID="external-open-error"
            accessibilityLiveRegion="polite"
            style={[typography.caption, { color: palette.textPrimary }]}
          >
            {externalOpenError}
            {resolution.guidance?.state !== "clarify"
              ? ` Bağlantı (seçip kopyalayabilirsin): ${resolution.url}`
              : ""}
          </Text>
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

        {needsClarification ? (
          <View style={{ flexGrow: 1, justifyContent: "center", paddingVertical: 24 }}>
            <Text
              testID="clarification-message"
              accessibilityRole="header"
              accessibilityLiveRegion="polite"
              style={[typography.heroTitle, { color: palette.textPrimary, textAlign: "center" }]}
            >
              {resolution.guidance?.question ?? resolution.guidance?.summary}
            </Text>
            {onChooseOption
              ? resolution.guidance?.options?.map((option) => (
                  <SpringPressable
                    key={option.id}
                    accessibilityRole="button"
                    accessibilityLabel={option.label}
                    disabled={isBusy}
                    onPress={() => onChooseOption(option.id)}
                    style={{
                      minHeight: touchTarget.minimum,
                      justifyContent: "center",
                      padding: spacing.md,
                      marginTop: spacing.sm,
                      borderRadius: radius.card,
                      backgroundColor: palette.glassSurface,
                    }}
                  >
                    <Text
                      style={[typography.body, { color: palette.textPrimary, textAlign: "center" }]}
                    >
                      {option.label}
                    </Text>
                  </SpringPressable>
                ))
              : null}
          </View>
        ) : hasZeroCriteria ? (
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
          <Reveal
            style={[
              styles.criteriaCard,
              { gap: 8, paddingVertical: layout.isShortHeight ? 4 : 24 },
            ]}
          >
            <View style={[styles.chipList, { gap: 8 }]}>
              {renderedGroups.map((group) => (
                <View
                  key={group.groupId}
                  style={[styles.groupSection, { gap: 8 }]}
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
                    <View key={item.chip.criterionId} style={{ gap: spacing.xs, width: "100%" }}>
                      {group.kind === "any_of"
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
                    </View>
                  ))}
                </View>
              ))}
            </View>
          </Reveal>
        )}

        {showFooter && canRestore && onRestoreLast ? (
          <UndoAction message={undoMessage} disabled={isBusy} onRestore={onRestoreLast} />
        ) : null}
      </View>

      {showFooter ? (
        <RedirectCTA
          onEditQuery={onEditQuery}
          onRemoveCriterion={onRemoveCriterion}
          warnings={warnings}
          ctaLabel={ctaLabel}
          disabled={ctaDisabled || resolution.guidance?.state === "clarify"}
          externalOpenError={externalOpenError}
          isBusy={isBusy}
          isOpeningExternal={isOpeningExternal}
          onPressOpenExternal={onPressOpenExternal}
          resolution={resolution}
        />
      ) : null}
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
    flexGrow: 1,
    width: "100%",
    gap: 12,
    paddingVertical: 12,
  },
  criteriaCard: {
    flexGrow: 1,
    justifyContent: "center",
    paddingVertical: 24,
    width: "100%",
  },
  chipList: {
    width: "100%",
    marginBottom: 0,
  },
  groupSection: {
    width: "100%",
  },
  swatchStack: {
    flexDirection: "row",
    alignItems: "center",
  },
  compactIconBtn: {
    minWidth: 48,
    minHeight: 48,
    alignItems: "center",
    justifyContent: "center",
  },
  priceEditorCard: {
    minWidth: 0,
    width: "100%",
    marginRight: 0,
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
