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

import { HehIcon } from "@/components/HehIcon";
import type { SpeechSessionState } from "@/services/speech";
import { useHehTheme } from "@/theme";

import { MAX_SEARCH_QUERY_LENGTH, validateSearchQuery } from "../types";
import { MicrophoneOrbit, SpringPressable, WEB_CARD_BLUR, WEB_GLASS_BLUR } from "./SearchSurface";

export interface ListeningProps {
  readonly state: SpeechSessionState;
  readonly isParsing?: boolean;
  readonly onStopListening: () => void;
  readonly onCancelListening: () => void;
  readonly onDraftChange?: (transcript: string) => void;
  readonly onSubmitEditedTranscript: (transcript: string) => void;
  readonly onRetryVoice: () => void;
}

const WEB_NO_OUTLINE: TextStyle | undefined =
  Platform.OS === "web" ? ({ outlineStyle: "none" } as unknown as TextStyle) : undefined;

/**
 * Monochrome partial-vs-final STT surface (`D29` / `mobile/Listening.tsx`).
 * - Clearly marks `listening`/`stopping` text as ephemeral live hypotheses (never edits/submits early).
 * - Exposes a clean editable `finalTranscript` TextInput once finalized so users can fix ASR slips
 *   (phonetic brand names, numbers) before or after 1-RTT M0 review without re-recording.
 */
export function Listening({
  state,
  isParsing = false,
  onStopListening,
  onCancelListening,
  onDraftChange,
  onSubmitEditedTranscript,
  onRetryVoice,
}: ListeningProps) {
  const { palette, shadows, typography, spacing, radius, borderWidth, touchTarget, hitSlop } =
    useHehTheme();

  const [prevFinalTranscript, setPrevFinalTranscript] = useState(state.finalTranscript);
  const [draftTranscript, setDraftTranscript] = useState(state.finalTranscript);
  if (state.finalTranscript !== prevFinalTranscript) {
    setPrevFinalTranscript(state.finalTranscript);
    setDraftTranscript(state.finalTranscript);
  }

  const isListeningPhase =
    state.status === "permission_request" ||
    state.status === "starting" ||
    state.status === "listening" ||
    state.status === "stopping";

  if (isListeningPhase) {
    return (
      <View
        accessibilityLiveRegion="polite"
        style={styles.listeningContainer}
        testID="voice-listening-card"
      >
        <MicrophoneOrbit
          listening
          onPress={onStopListening}
          disabled={state.status !== "listening" && state.status !== "starting"}
          label="Dinlemeyi bitir"
          testID="voice-waveform"
        />

        <View style={styles.statusHeader}>
          <Text
            style={[styles.listeningTitle, { color: palette.textPrimary }]}
            testID="voice-listening-status"
          >
            {state.status === "permission_request"
              ? "Mikrofon izni bekleniyor..."
              : state.status === "stopping"
                ? "Konuşma sonlandırılıyor..."
                : "Dinliyorum..."}
          </Text>
          <View
            style={[
              styles.ephemeralPill,
              {
                backgroundColor: palette.surfaceMuted,
                borderWidth: 1,
                borderColor: palette.hairlineRim,
              },
            ]}
          >
            <Text
              testID="voice-partial-badge"
              style={{ color: palette.textSecondary, fontSize: 11, fontWeight: "500" }}
            >
              Anlık (geçici)
            </Text>
          </View>
        </View>

        {state.partialTranscript ? (
          <Text
            testID="voice-partial-transcript"
            style={[styles.partialText, { color: palette.textSecondary }]}
          >
            {state.partialTranscript}
          </Text>
        ) : null}

        <View style={styles.controlsCluster}>
          {state.status === "listening" || state.status === "starting" ? (
            <SpringPressable
              accessibilityRole="button"
              accessibilityLabel="Dinlemeyi bitir"
              testID="voice-mic-stop"
              onPress={onStopListening}
              pressScale={0.92}
              pressOpacity={0.86}
              style={[
                styles.stopButton,
                shadows.elevated,
                WEB_GLASS_BLUR,
                {
                  backgroundColor: palette.glassElevated,
                  borderWidth: 1,
                  borderColor: palette.glassRim,
                },
              ]}
            >
              <HehIcon name="stop" size={20} color={palette.textPrimary} />
            </SpringPressable>
          ) : null}
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Sesli aramayı iptal et"
            testID="voice-mic-cancel"
            onPress={onCancelListening}
            style={({ pressed }) => [styles.cancelButton, { opacity: pressed ? 0.5 : 1 }]}
          >
            <Text style={{ fontSize: 13, fontWeight: "500", color: palette.textSecondary }}>
              İptal
            </Text>
          </Pressable>
        </View>
      </View>
    );
  }

  if (state.status !== "transcribed" || !state.finalTranscript) {
    return null;
  }

  const draftValidation = validateSearchQuery(draftTranscript);
  const hasEditedDraft = draftTranscript.trim() !== state.finalTranscript.trim();
  const canSubmitDraft = draftValidation.valid && !isParsing;

  return (
    <View
      style={[
        styles.card,
        shadows.card,
        WEB_CARD_BLUR,
        {
          borderRadius: radius.card,
          borderWidth: borderWidth.hairline,
          borderColor: palette.glassRim,
          backgroundColor: palette.glassSurface,
          paddingHorizontal: spacing.md,
          paddingVertical: spacing.md,
          gap: spacing.sm,
        },
      ]}
      testID="voice-final-transcript-box"
    >
      <View style={styles.headerRow}>
        <Text
          maxFontSizeMultiplier={typography.badge.maxFontSizeMultiplier}
          style={[typography.badge, { color: palette.textMuted }]}
          testID="voice-final-badge"
        >
          Son Transkript (Düzenlenebilir)
        </Text>
        <Text
          maxFontSizeMultiplier={typography.body.maxFontSizeMultiplier}
          numberOfLines={1}
          style={[typography.caption, { color: palette.textSecondary, flexShrink: 1 }]}
          testID="voice-final-transcript"
        >
          {state.finalTranscript}
        </Text>
      </View>

      <TextInput
        accessibilityHint="Sesli tanıma sonucunda yanlış kelime varsa düzeltebilirsin"
        accessibilityLabel="Algılanan arama metnini düzenle"
        autoCapitalize="none"
        autoCorrect={false}
        blurOnSubmit
        maxLength={MAX_SEARCH_QUERY_LENGTH}
        multiline
        onChangeText={(nextText) => {
          setDraftTranscript(nextText);
          onDraftChange?.(nextText);
        }}
        onSubmitEditing={() => {
          if (canSubmitDraft) {
            onSubmitEditedTranscript(draftTranscript.trim());
          }
        }}
        placeholder="Algılanan aramayı düzenle..."
        placeholderTextColor={palette.textMuted}
        returnKeyType="search"
        style={[
          typography.body,
          styles.transcriptInput,
          WEB_NO_OUTLINE,
          {
            borderRadius: 16,
            borderWidth: borderWidth.hairline,
            borderColor: draftValidation.valid ? palette.hairlineRim : palette.borderFocus,
            backgroundColor: palette.surfaceMuted,
            color: palette.textPrimary,
            paddingHorizontal: spacing.sm,
            paddingVertical: spacing.xs,
          },
        ]}
        testID="voice-transcript-input"
        value={draftTranscript}
      />

      {!draftValidation.valid && draftValidation.errorMessage ? (
        <Text
          maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
          style={[typography.caption, { color: palette.textSecondary }]}
          testID="voice-transcript-validation-error"
        >
          {draftValidation.errorMessage}
        </Text>
      ) : null}

      <View style={[styles.actionRow, { gap: spacing.xs }]}>
        {hasEditedDraft ? (
          <SpringPressable
            accessibilityLabel="Düzeltilen metinle yeniden ara"
            accessibilityRole="button"
            accessibilityState={{ disabled: !canSubmitDraft }}
            containerStyle={styles.flexButton}
            disabled={!canSubmitDraft}
            hitSlop={hitSlop}
            onPress={() => onSubmitEditedTranscript(draftTranscript.trim())}
            pressScale={0.965}
            pressOpacity={0.9}
            style={[
              styles.button,
              canSubmitDraft ? shadows.pillAction : undefined,
              {
                minHeight: touchTarget.minimum,
                borderRadius: radius.pill,
                backgroundColor: !canSubmitDraft
                  ? palette.ctaDisabledBackground
                  : palette.ctaBackground,
                paddingHorizontal: spacing.md,
              },
            ]}
            testID="voice-transcript-submit"
          >
            <Text
              maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
              style={[
                typography.chip,
                { color: canSubmitDraft ? palette.ctaText : palette.ctaDisabledText },
              ]}
            >
              Düzeltmeyi Ara
            </Text>
          </SpringPressable>
        ) : null}

        <SpringPressable
          accessibilityLabel="Yeniden dinle"
          accessibilityRole="button"
          accessibilityState={{ disabled: isParsing }}
          disabled={isParsing}
          hitSlop={hitSlop}
          onPress={onRetryVoice}
          pressScale={0.96}
          pressOpacity={0.86}
          style={[
            styles.button,
            shadows.glass,
            WEB_GLASS_BLUR,
            {
              minHeight: touchTarget.minimum,
              borderRadius: radius.pill,
              borderWidth: borderWidth.hairline,
              borderColor: palette.glassRim,
              backgroundColor: palette.glassPill,
              paddingHorizontal: spacing.md,
            },
          ]}
          testID="voice-relisten-button"
        >
          <Text
            maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
            style={[typography.chip, { color: palette.textPrimary }]}
          >
            Yeniden Söyle
          </Text>
        </SpringPressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  listeningContainer: {
    width: "100%",
    alignItems: "center",
    gap: 14,
  },
  statusHeader: {
    alignItems: "center",
    gap: 8,
  },
  listeningTitle: {
    fontSize: 20,
    fontWeight: "600",
    letterSpacing: -0.4,
  },
  ephemeralPill: {
    borderRadius: 9999,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  partialText: {
    textAlign: "center",
    fontSize: 17,
    lineHeight: 24,
    maxWidth: 320,
    paddingHorizontal: 12,
  },
  controlsCluster: {
    alignItems: "center",
    gap: 10,
    marginTop: 20,
  },
  stopButton: {
    width: 62,
    height: 62,
    borderRadius: 31,
    alignItems: "center",
    justifyContent: "center",
  },
  cancelButton: {
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 20,
  },
  card: {
    width: "100%",
  },
  headerRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  transcriptInput: {
    minHeight: 52,
    textAlignVertical: "top",
  },
  actionRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
  },
  button: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
  },
  flexButton: {
    flex: 1,
  },
});
