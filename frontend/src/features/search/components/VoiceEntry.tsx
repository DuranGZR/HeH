import { useLayoutEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { useSpeechSession, type SpeechProvider } from "@/services/speech";
import { useHehTheme } from "@/theme";

import { Listening } from "./Listening";
import { MicrophoneOrbit, SearchStage, SpringPressable, WEB_GLASS_BLUR } from "./SearchSurface";

export interface VoiceEntryProps {
  readonly isActive?: boolean;
  readonly startButtonTestID?: string;
  readonly onActiveChange?: (active: boolean) => void;
  readonly onTranscriptDraft?: (text: string) => void;
  readonly speechProvider?: SpeechProvider;
  readonly isParsing?: boolean;
  readonly parseErrorMessage?: string | null;
  readonly onTranscriptReady: (transcript: string) => void;
  readonly onSwitchToText: (prefillQuery?: string) => void;
  readonly onVoiceActivityStart?: () => void;
  readonly openSettingsImpl?: () => Promise<void>;
}

/**
 * Monochrome voice search entry panel (`D27`–`D30` / `SCREEN-02`).
 * Requires explicit tap before microphone/speech permission activation (`US-01`, `US-09`),
 * composes `Listening` for partial-vs-final separation & editable transcript refinement,
 * supports offline/weak-network retry without re-recording, and offers one-tap text fallback.
 */
export function VoiceEntry({
  isActive = true,
  startButtonTestID = "voice-mic-toggle",
  onActiveChange,
  onTranscriptDraft,
  speechProvider,
  isParsing = false,
  parseErrorMessage = null,
  onTranscriptReady,
  onSwitchToText,
  onVoiceActivityStart,
  openSettingsImpl,
}: VoiceEntryProps) {
  const { palette, shadows, typography, spacing, radius, borderWidth, touchTarget, hitSlop } =
    useHehTheme();

  const speech = useSpeechSession({
    provider: speechProvider,
    locale: "tr-TR",
    syncPermissionOnMount: false,
    openSettingsImpl,
    onFinalTranscript: (text) => {
      if (isActive) onTranscriptReady(text);
    },
  });
  const cancelListening = speech.cancelListening;
  useLayoutEffect(() => {
    if (!isActive) cancelListening();
  }, [cancelListening, isActive]);

  const [prevFinal, setPrevFinal] = useState(speech.state.finalTranscript);
  const [editedTranscript, setEditedTranscript] = useState(speech.state.finalTranscript);
  if (speech.state.finalTranscript !== prevFinal) {
    setPrevFinal(speech.state.finalTranscript);
    setEditedTranscript(speech.state.finalTranscript);
  }

  const activeError = parseErrorMessage ?? speech.state.errorMessage ?? null;
  const micButtonDisabled = !isActive || isParsing;
  const retryCandidate = editedTranscript.trim() || speech.state.finalTranscript.trim();
  const canRetryFailedParse = Boolean(parseErrorMessage && retryCandidate && !isParsing);
  const isListeningPhase =
    speech.state.status === "permission_request" ||
    speech.state.status === "starting" ||
    speech.state.status === "listening" ||
    speech.state.status === "stopping";

  useLayoutEffect(() => {
    onActiveChange?.(isListeningPhase);
  }, [isListeningPhase, onActiveChange]);
  useLayoutEffect(() => {
    if (speech.transcript) onTranscriptDraft?.(speech.transcript);
  }, [speech.transcript, onTranscriptDraft]);
  const handleFallbackPress = (): void => {
    speech.cancelListening();
    const carryOver = editedTranscript.trim() || speech.transcript.trim();
    onSwitchToText(carryOver || undefined);
  };

  const handleStartVoice = (): void => {
    if (!isActive) return;
    onVoiceActivityStart?.();
    void speech.startListening();
  };

  const handleRetryVoice = (): void => {
    if (!isActive) return;
    onVoiceActivityStart?.();
    speech.resetSession();
    setEditedTranscript("");
    void speech.startListening();
  };

  const startControl = (
    <MicrophoneOrbit
      testID={startButtonTestID}
      onPress={handleStartVoice}
      disabled={micButtonDisabled}
      label={isParsing ? "Hazırlanıyor..." : "Sesli aramayı başlat"}
    />
  );

  return (
    <View style={[styles.container, { gap: spacing.md }]} testID="voice-entry-fallback-box">
      {!isListeningPhase &&
      speech.state.status !== "transcribed" &&
      !speech.state.requiresConfirmation ? (
        activeError ? (
          startControl
        ) : (
          <SearchStage visual={startControl} />
        )
      ) : null}

      <Listening
        isParsing={isParsing}
        onCancelListening={speech.cancelListening}
        onDraftChange={setEditedTranscript}
        onRetryVoice={handleRetryVoice}
        onStopListening={speech.stopListening}
        onSubmitEditedTranscript={(nextText) => {
          onVoiceActivityStart?.();
          setEditedTranscript(nextText);
          onTranscriptReady(nextText);
        }}
        state={speech.state}
      />

      {activeError ? (
        <View
          accessibilityLiveRegion="polite"
          style={[styles.errorSection, { gap: spacing.sm, paddingHorizontal: spacing.sm }]}
        >
          <Text
            maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
            style={[typography.caption, styles.errorText, { color: palette.textSecondary }]}
            testID="voice-search-error"
          >
            {activeError}
          </Text>

          {speech.isPermissionBlocked || canRetryFailedParse ? (
            <View style={[styles.actionRow, { gap: spacing.xs }]}>
              {speech.isPermissionBlocked ? (
                <SpringPressable
                  accessibilityLabel="Cihaz ayarlarını aç"
                  accessibilityRole="button"
                  hitSlop={hitSlop}
                  onPress={() => {
                    void speech.openAppSettings();
                  }}
                  pressScale={0.96}
                  pressOpacity={0.86}
                  style={[
                    styles.button,
                    shadows.glass,
                    WEB_GLASS_BLUR,
                    {
                      minHeight: touchTarget.iosMinimum,
                      borderRadius: radius.pill,
                      borderWidth: borderWidth.hairline,
                      borderColor: palette.glassRim,
                      backgroundColor: !speech.isAvailable
                        ? palette.ctaBackground
                        : palette.glassPill,
                      paddingHorizontal: spacing.md,
                    },
                  ]}
                  testID="voice-open-settings-button"
                >
                  <Text
                    maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
                    style={[typography.chip, { color: palette.textPrimary }]}
                  >
                    Ayarları Aç
                  </Text>
                </SpringPressable>
              ) : null}

              {canRetryFailedParse ? (
                <SpringPressable
                  accessibilityLabel="Tekrar dene"
                  accessibilityRole="button"
                  hitSlop={hitSlop}
                  onPress={() => onTranscriptReady(retryCandidate)}
                  pressScale={0.965}
                  pressOpacity={0.9}
                  style={[
                    styles.button,
                    shadows.pillAction,
                    {
                      minHeight: touchTarget.iosMinimum,
                      borderRadius: radius.pill,
                      backgroundColor: palette.ctaBackground,
                      paddingHorizontal: spacing.md,
                    },
                  ]}
                  testID="voice-retry-parse-button"
                >
                  <Text
                    maxFontSizeMultiplier={typography.chip.maxFontSizeMultiplier}
                    style={[typography.chip, { color: palette.ctaText }]}
                  >
                    Tekrar Dene
                  </Text>
                </SpringPressable>
              ) : null}
            </View>
          ) : null}
        </View>
      ) : null}

      {activeError ||
      speech.state.finalTranscript ||
      speech.state.requiresConfirmation ||
      speech.state.status === "cancelled" ? (
        <SpringPressable
          accessibilityLabel="Yazarak devam et"
          accessibilityRole="button"
          hitSlop={hitSlop}
          onPress={handleFallbackPress}
          pressScale={0.965}
          pressOpacity={0.88}
          style={[
            styles.button,
            shadows.glass,
            WEB_GLASS_BLUR,
            {
              minHeight: touchTarget.minimum,
              height: 52,
              borderRadius: radius.pill,
              borderWidth: borderWidth.hairline,
              borderColor: palette.glassRim,
              paddingHorizontal: spacing.xl,
              backgroundColor: !speech.isAvailable ? palette.ctaBackground : palette.glassPill,
            },
          ]}
          testID="voice-fallback-text-button"
        >
          <Text
            maxFontSizeMultiplier={typography.button.maxFontSizeMultiplier}
            style={[
              typography.button,
              { color: !speech.isAvailable ? palette.ctaText : palette.textPrimary },
            ]}
          >
            Yazarak Devam Et
          </Text>
        </SpringPressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: "center",
    width: "100%",
    alignItems: "center",
  },
  errorSection: {
    width: "100%",
    alignItems: "center",
  },
  errorText: {
    textAlign: "center",
  },
  actionRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
  },
  button: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
  },
});
