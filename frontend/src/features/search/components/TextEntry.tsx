import { useRef, useState, type ComponentRef } from "react";
import {
  ActivityIndicator,
  Animated,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextStyle,
} from "react-native";

import { HehIcon } from "@/components/HehIcon";
import { useHehTheme } from "@/theme";

import { EXAMPLE_SEARCH_PROMPTS, MAX_SEARCH_QUERY_LENGTH, validateSearchQuery } from "../types";
import { EditorialHeadline, SpringPressable, WEB_CARD_BLUR, WEB_GLASS_BLUR } from "./SearchSurface";

export interface TextEntryProps {
  readonly query: string;
  readonly onChangeQuery: (value: string) => void;
  readonly onSubmit: () => void;
  readonly errorMessage?: string | null;
  readonly isBusy?: boolean;
  readonly autoFocus?: boolean;
  readonly onRetry?: () => void;
  readonly prompts?: readonly string[];
  readonly showPrompts?: boolean;
}

const CHAR_COUNTER_THRESHOLD = 420;

const WEB_NO_OUTLINE: TextStyle | undefined =
  Platform.OS === "web" ? ({ outlineStyle: "none" } as unknown as TextStyle) : undefined;

/**
 * Minimal natural-Turkish text entry experience (`D22` / `SCREEN-03`).
 * Keeps only the centered search box and submit action, with clean validation/offline recovery.
 */
export function TextEntry({
  query,
  onChangeQuery,
  onSubmit,
  errorMessage,
  isBusy = false,
  autoFocus = false,
  onRetry,
  prompts = EXAMPLE_SEARCH_PROMPTS,
  showPrompts = false,
}: TextEntryProps) {
  const { palette, shadows, reducedMotion, typography, spacing, radius, touchTarget, hitSlop } =
    useHehTheme();

  const inputRef = useRef<ComponentRef<typeof TextInput>>(null);
  const [isFocused, setIsFocused] = useState(false);
  const [blankSubmitAttempted, setBlankSubmitAttempted] = useState(false);
  const [shakeX] = useState(() => new Animated.Value(0));

  const validation = validateSearchQuery(query);
  const canSubmit = validation.valid && !isBusy;

  // Derived invalid feedback: immediately clears once input becomes valid without effect hooks.
  const localValidationError =
    validation.reason === "control_chars" || validation.reason === "too_long"
      ? validation.errorMessage
      : blankSubmitAttempted && !validation.valid
        ? validation.errorMessage
        : null;

  const activeError = errorMessage ?? localValidationError;
  const shouldShowPrompts = showPrompts && prompts.length > 0 && !query.trim() && !isBusy;
  const shouldShowCounter = query.length >= CHAR_COUNTER_THRESHOLD;

  const focusInput = (): void => {
    inputRef.current?.focus();
  };

  const handleChangeText = (nextValue: string): void => {
    if (blankSubmitAttempted && nextValue.trim().length > 0) {
      setBlankSubmitAttempted(false);
    }
    onChangeQuery(nextValue);
  };

  const handleClearPress = (): void => {
    setBlankSubmitAttempted(false);
    onChangeQuery("");
    focusInput();
  };

  const handlePromptPress = (promptText: string): void => {
    setBlankSubmitAttempted(false);
    onChangeQuery(promptText);
    focusInput();
  };

  const triggerShake = (): void => {
    if (reducedMotion) return;
    const useNative = Platform.OS !== "web";
    Animated.sequence([
      Animated.timing(shakeX, { toValue: -6, duration: 48, useNativeDriver: useNative }),
      Animated.timing(shakeX, { toValue: 6, duration: 48, useNativeDriver: useNative }),
      Animated.timing(shakeX, { toValue: -4, duration: 42, useNativeDriver: useNative }),
      Animated.timing(shakeX, { toValue: 3, duration: 42, useNativeDriver: useNative }),
      Animated.timing(shakeX, { toValue: 0, duration: 40, useNativeDriver: useNative }),
    ]).start();
  };

  const handleSubmitAttempt = (): void => {
    if (isBusy) {
      return;
    }
    if (!validation.valid) {
      if (validation.reason === "empty") {
        setBlankSubmitAttempted(true);
      }
      triggerShake();
      focusInput();
      return;
    }
    setBlankSubmitAttempted(false);
    onSubmit();
  };

  return (
    <View style={[styles.wrapper, { gap: 16 }]} testID="text-search-composer">
      <EditorialHeadline
        leading="Aradığını"
        accent="yaz."
        subtitle="Fiyat, renk, marka veya bedeni doğal Türkçe ile belirt."
      />
      <Animated.View style={{ transform: reducedMotion ? [] : [{ translateX: shakeX }] }}>
        <View
          style={[
            styles.inputCard,
            isFocused ? shadows.elevated : shadows.card,
            WEB_CARD_BLUR,
            {
              borderRadius: radius.card,
              borderWidth: isFocused ? 2 : 1,
              borderColor: activeError || isFocused ? palette.borderFocus : palette.glassRim,
              backgroundColor: isFocused ? palette.surfaceElevated : palette.glassSurface,
              paddingHorizontal: 20,
              paddingVertical: 18,
            },
          ]}
          testID="text-search-input-card"
        >
          <TextInput
            ref={inputRef}
            accessibilityHint="Fiyat, renk, marka veya beden gibi ölçütleri Türkçe yaz"
            accessibilityLabel="Arama metni"
            autoCapitalize="none"
            autoCorrect
            autoFocus={autoFocus}
            blurOnSubmit
            maxLength={MAX_SEARCH_QUERY_LENGTH}
            multiline
            onBlur={() => setIsFocused(false)}
            onChangeText={handleChangeText}
            onFocus={() => setIsFocused(true)}
            onSubmitEditing={handleSubmitAttempt}
            placeholder=""
            placeholderTextColor={palette.textMuted}
            returnKeyType="search"
            submitBehavior="submit"
            style={[
              typography.body,
              styles.inputField,
              WEB_NO_OUTLINE,
              {
                color: palette.textPrimary,
                borderWidth: 0,
                fontSize: 16,
                lineHeight: 23,
              },
            ]}
            testID="text-search-input"
            value={query}
          />

          {query.length > 0 ? (
            <Pressable
              accessibilityHint="Arama kutusundaki metni temizler ve odağı korur"
              accessibilityLabel="Metni temizle"
              accessibilityRole="button"
              hitSlop={hitSlop}
              onPress={handleClearPress}
              style={({ pressed }) => [
                styles.clearButton,
                {
                  minWidth: touchTarget.iosMinimum,
                  minHeight: touchTarget.iosMinimum,
                  opacity: pressed ? 0.5 : 1,
                },
              ]}
              testID="text-search-clear"
            >
              <View
                style={[
                  styles.clearCircle,
                  { backgroundColor: palette.surfaceMuted, borderColor: palette.hairlineRim },
                ]}
              >
                <HehIcon name="close" size={14} color={palette.textSecondary} />
              </View>
            </Pressable>
          ) : null}
        </View>
      </Animated.View>

      {shouldShowCounter ? (
        <View style={styles.counterRow}>
          <Text
            maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
            style={[typography.caption, { color: palette.textMuted }]}
            testID="text-search-char-count"
          >
            {`${query.length}/${MAX_SEARCH_QUERY_LENGTH}`}
          </Text>
        </View>
      ) : null}

      {activeError ? (
        <View
          accessibilityLiveRegion="polite"
          style={[
            styles.errorContainer,
            shadows.glass,
            WEB_GLASS_BLUR,
            {
              borderRadius: 20,
              borderWidth: 1,
              borderColor: palette.glassRim,
              backgroundColor: palette.glassSurface,
              paddingHorizontal: 14,
              paddingVertical: 12,
              gap: 10,
            },
          ]}
          testID="text-search-error"
        >
          <View style={[styles.errorBannerRow, { gap: spacing.xs }]}>
            <HehIcon name="info" size={16} color={palette.iconSecondary} />
            <Text
              maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
              style={[typography.caption, { color: palette.textSecondary, flex: 1 }]}
            >
              {activeError}
            </Text>
          </View>
          <View
            style={[styles.errorActionsRow, { gap: spacing.xs }]}
            testID="text-search-error-actions"
          >
            <Pressable
              accessibilityLabel="Düzenle"
              accessibilityRole="button"
              hitSlop={hitSlop}
              onPress={focusInput}
              style={({ pressed }) => [
                styles.recoveryButton,
                {
                  minHeight: touchTarget.iosMinimum,
                  borderRadius: radius.pill,
                  borderWidth: 1,
                  borderColor: palette.hairlineRim,
                  paddingHorizontal: spacing.md,
                  backgroundColor: pressed ? palette.surfacePressed : palette.surfaceElevated,
                },
              ]}
              testID="text-search-focus-edit"
            >
              <Text
                maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
                style={[typography.chip, { color: palette.textPrimary }]}
              >
                Düzenle
              </Text>
            </Pressable>

            {errorMessage && canSubmit ? (
              <Pressable
                accessibilityLabel="Tekrar Dene"
                accessibilityRole="button"
                hitSlop={hitSlop}
                onPress={onRetry ?? handleSubmitAttempt}
                style={({ pressed }) => [
                  styles.recoveryButton,
                  {
                    minHeight: touchTarget.iosMinimum,
                    borderRadius: radius.pill,
                    borderWidth: 1,
                    borderColor: palette.hairlineRim,
                    paddingHorizontal: spacing.md,
                    backgroundColor: pressed ? palette.surfacePressed : palette.surfaceElevated,
                  },
                ]}
                testID="text-search-retry"
              >
                <Text
                  maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
                  style={[typography.chip, { color: palette.textPrimary }]}
                >
                  Tekrar Dene
                </Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      ) : null}

      <SpringPressable
        accessibilityHint="Yazdığın ölçütleri inceleme ve bağlantı oluşturma adımına taşır"
        accessibilityLabel={isBusy ? "Hazırlanıyor..." : "Ara"}
        accessibilityRole="button"
        accessibilityState={{ disabled: !canSubmit, busy: isBusy }}
        disabled={!canSubmit}
        hitSlop={hitSlop}
        onPress={handleSubmitAttempt}
        pressScale={0.965}
        pressOpacity={0.9}
        style={[
          styles.submitButton,
          canSubmit ? shadows.pillAction : undefined,
          {
            minHeight: touchTarget.minimum,
            height: 54,
            borderRadius: radius.pill,
            paddingHorizontal: spacing.xl,
            gap: spacing.xs,
            backgroundColor: !canSubmit ? palette.ctaDisabledBackground : palette.ctaBackground,
          },
        ]}
        testID="text-search-submit"
      >
        {isBusy ? <ActivityIndicator color={palette.ctaDisabledText} size="small" /> : null}
        <Text
          maxFontSizeMultiplier={typography.button.maxFontSizeMultiplier}
          style={[
            typography.button,
            {
              fontSize: 15,
              fontWeight: "600",
              letterSpacing: -0.2,
              color: canSubmit ? palette.ctaText : palette.ctaDisabledText,
            },
          ]}
        >
          {isBusy ? "Hazırlanıyor..." : "Ara"}
        </Text>
        {!isBusy ? (
          <HehIcon
            name="arrowRight"
            size={18}
            color={canSubmit ? palette.ctaText : palette.ctaDisabledText}
            strokeWidth={1.7}
          />
        ) : null}
      </SpringPressable>

      {shouldShowPrompts ? (
        <View style={[styles.promptsSection, { gap: 10 }]} testID="text-search-prompts">
          <View style={[styles.promptsWrap, { gap: spacing.xs }]}>
            {prompts.map((promptText, idx) => (
              <SpringPressable
                key={promptText}
                accessibilityHint="Arama kutusunu bu örnekle doldurur"
                accessibilityLabel={promptText}
                accessibilityRole="button"
                hitSlop={hitSlop}
                onPress={() => handlePromptPress(promptText)}
                pressScale={0.95}
                pressOpacity={0.86}
                style={[
                  styles.promptChip,
                  shadows.glass,
                  WEB_GLASS_BLUR,
                  {
                    minHeight: touchTarget.minimum,
                    borderRadius: radius.pill,
                    borderWidth: 1,
                    borderColor: palette.glassRim,
                    backgroundColor: palette.glassPill,
                    paddingHorizontal: 14,
                    paddingVertical: 10,
                  },
                ]}
                testID={`text-prompt-chip-${idx}`}
              >
                <Text
                  maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
                  style={[typography.caption, { color: palette.textPrimary, fontWeight: "500" }]}
                >
                  {promptText}
                </Text>
              </SpringPressable>
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    width: "100%",
  },
  inputCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
  },
  inputField: {
    flex: 1,
    minWidth: 0,
    minHeight: 78,
    maxHeight: 144,
    textAlignVertical: "top",
  },
  clearButton: {
    alignItems: "center",
    justifyContent: "center",
  },
  clearCircle: {
    width: 28,
    height: 28,
    borderRadius: 14,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  counterRow: {
    alignItems: "flex-end",
  },
  promptsSection: {
    width: "100%",
    marginTop: 6,
  },
  promptsWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
  },
  promptChip: {
    justifyContent: "center",
  },
  errorContainer: {
    width: "100%",
  },
  errorBannerRow: {
    flexDirection: "row",
    alignItems: "center",
  },
  errorActionsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
  },
  recoveryButton: {
    alignItems: "center",
    justifyContent: "center",
  },
  submitButton: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
  },
});
