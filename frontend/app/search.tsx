import { useIsFocused, useLocalSearchParams, useRouter } from "expo-router";
import { useEffect, useRef, useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import {
  PreparingSearch,
  SearchHeader,
  SearchSurface,
  visuallyHidden,
} from "@/features/search/components/SearchSurface";

import {
  MoreMenuModal,
  CriteriaReviewPanel,
  TextSearchComposer,
  VoiceEntry,
  canSubmitSearchQuery,
  useSearchFlow,
} from "@/features/search";
import { normalizeSearchModeParam } from "@/services/widgets/deepLink";
import { finishWidgetLaunch } from "@/services/widgets/launchMetrics";
import { useAccount } from "@/services/account/context";
import { useLocalStore } from "@/services/storage";
import { useHehTheme } from "@/theme";

/**
 * Search entry & 1-RTT review route (`heh://search?mode=voice|text`).
 * Voice entry requires explicit foreground consent; text queries show editable CriteriaReview.
 */
export default function SearchEntryScreen() {
  const { widgetLaunch, cloudReplay } = useLocalSearchParams<{
    widgetLaunch?: string | string[];
    cloudReplay?: string;
  }>();
  const account = useAccount();
  const launch =
    typeof widgetLaunch === "string" && /^[1-9][0-9]{0,9}$/.test(widgetLaunch)
      ? widgetLaunch
      : undefined;
  return (
    <SearchEntryContent
      key={`${launch ?? "app"}:${cloudReplay ? (account.user?.id ?? "guest") : "local"}`}
      widgetLaunch={launch}
    />
  );
}

function SearchEntryContent({ widgetLaunch }: { widgetLaunch?: string }) {
  const { getReplay } = useAccount();
  const router = useRouter();
  const isFocused = useIsFocused();
  const params = useLocalSearchParams<{
    mode?: string | string[];
    q?: string | string[];
    replayId?: string | string[];
    cloudReplay?: string;
  }>();
  const mode = normalizeSearchModeParam(params.mode);
  const initialQuery = Array.isArray(params.q) ? (params.q[0] ?? "") : (params.q ?? "");
  const replayId = Array.isArray(params.replayId)
    ? (params.replayId[0] ?? "")
    : (params.replayId ?? "");

  useEffect(() => {
    if (widgetLaunch) finishWidgetLaunch(widgetLaunch);
  }, [widgetLaunch]);

  const [prevInitialQuery, setPrevInitialQuery] = useState<string>(initialQuery);
  const [queryText, setQueryText] = useState<string>(initialQuery);
  if (initialQuery !== prevInitialQuery) {
    setPrevInitialQuery(initialQuery);
    setQueryText(initialQuery);
  }
  const { palette, reducedMotion } = useHehTheme();
  const { isReady, settings, storageError, recordSearch, getHistoryById } = useLocalStore();
  const [menuOpen, setMenuOpen] = useState(false);
  const [editingQuery, setEditingQuery] = useState(false);
  const [exiting, setExiting] = useState(false);

  const {
    phase,
    intent,
    resolution,
    chips,
    criteriaGroups,
    summaryText,
    ctaLabel,
    warnings,
    errorMessage,
    externalOpenError,
    lastRequestId,
    activeSessionId,
    canRestore,
    runParse,
    replaySavedIntent,
    removeCriterion,
    removeOrOption,
    updatePriceRange,
    restoreLastRemoved,
    openExternalResult,
    clearError,
    reset,
  } = useSearchFlow();

  const prevRouteKeyRef = useRef<string | null>(null);
  const lastVoiceTranscriptRef = useRef<string | null>(null);
  const lastSavedFingerprintRef = useRef<string | null>(null);

  useEffect(() => {
    if (params.cloudReplay) {
      const routeKey = `cloud:${params.cloudReplay}`;
      if (prevRouteKeyRef.current === routeKey) return;
      prevRouteKeyRef.current = routeKey;
      const entry = getReplay(params.cloudReplay);
      reset();
      setQueryText(entry?.rawQuery ?? "");
      if (entry) void replaySavedIntent(entry);
      return;
    }
    if (replayId) {
      if (!isReady) return;
      const routeKey = `replay:${replayId}`;
      if (prevRouteKeyRef.current === routeKey) {
        return;
      }
      prevRouteKeyRef.current = routeKey;
      let cancelled = false;
      void getHistoryById(replayId).then((entry) => {
        if (cancelled) return;
        if (!entry) {
          reset();
          return;
        }
        setQueryText(entry.rawQuery);
        setEditingQuery(false);
        const replayFingerprint = `${entry.id}:${entry.rawQuery}:${entry.summaryText}:${(entry.intent.criteria ?? []).length}`;
        lastSavedFingerprintRef.current = replayFingerprint;
        void replaySavedIntent(entry);
      });
      return () => {
        cancelled = true;
      };
    }

    const routeKey = `${mode}:${initialQuery}`;
    const prevRouteKey = prevRouteKeyRef.current;
    if (prevRouteKey === routeKey) {
      return;
    }
    prevRouteKeyRef.current = routeKey;

    if (mode === "text" && initialQuery && lastVoiceTranscriptRef.current === initialQuery) {
      lastVoiceTranscriptRef.current = null;
      clearError();
      return;
    }
    if (mode === "text" && canSubmitSearchQuery(initialQuery)) {
      void runParse(initialQuery, "text");
      return;
    }
    if (prevRouteKey !== null && !initialQuery.trim()) {
      reset();
    }
  }, [
    clearError,
    getReplay,
    params.cloudReplay,
    getHistoryById,
    initialQuery,
    isReady,
    mode,
    replayId,
    replaySavedIntent,
    reset,
    runParse,
  ]);

  useEffect(() => {
    if (
      params.cloudReplay ||
      !isReady ||
      !settings.historyEnabled ||
      phase !== "reviewing" ||
      !intent ||
      !resolution ||
      !summaryText ||
      !activeSessionId
    ) {
      return;
    }
    const fingerprint = `${activeSessionId}:${lastRequestId ?? ""}:${resolution.mapping_version}:${(intent.criteria ?? []).length}:${resolution.url}`;
    if (lastSavedFingerprintRef.current === fingerprint) {
      return;
    }
    lastSavedFingerprintRef.current = fingerprint;
    void recordSearch({
      id: activeSessionId,
      rawQuery: intent.raw_query,
      inputSource: intent.input_source === "voice" ? "voice" : "text",
      intent,
      summaryText,
      appliedCount: (resolution.applied_filters ?? []).length,
      mappingVersion: resolution.mapping_version,
    });
  }, [
    activeSessionId,
    params.cloudReplay,
    intent,
    isReady,
    lastRequestId,
    phase,
    recordSearch,
    resolution,
    settings.historyEnabled,
    summaryText,
  ]);

  const isBusy = phase === "parsing" || phase === "resolving" || phase === "opening_external";

  const handleChangeQueryText = (nextText: string): void => {
    setQueryText(nextText);
    if (errorMessage) {
      clearError();
    }
  };

  const finishGoHome = (): void => {
    if (router.canGoBack()) router.back();
    else router.replace("/");
  };

  const goHome = (): void => {
    if (reducedMotion || Platform.OS !== "web") {
      finishGoHome();
      return;
    }
    if (!exiting) {
      setExiting(true);
    }
  };

  return (
    <SearchSurface testID="search-entry-screen" exiting={exiting} onExitComplete={finishGoHome}>
      <SearchHeader onMore={() => setMenuOpen(true)} onBack={goHome} />
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        style={styles.screen}
      >
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {storageError ? (
            <Text
              accessibilityLiveRegion="polite"
              testID="search-storage-error"
              style={{ color: palette.textSecondary, paddingVertical: 8 }}
            >
              {storageError}
            </Text>
          ) : null}
          <View pointerEvents="none" style={visuallyHidden}>
            <Text>Mikrofon yalnızca açık iznin ve dokunuşunla başlatılır.</Text>
          </View>
          {mode === "voice" ? (
            <View
              style={[
                styles.voice,
                ((resolution && !editingQuery) || phase === "parsing") && { display: "none" },
              ]}
            >
              <VoiceEntry
                isActive={isFocused}
                isParsing={phase === "parsing"}
                onSwitchToText={(prefill) => {
                  lastVoiceTranscriptRef.current = prefill ?? null;
                  router.replace({
                    pathname: "/search",
                    params: prefill ? { mode: "text", q: prefill } : { mode: "text" },
                  });
                }}
                onTranscriptReady={(spokenText) => {
                  setEditingQuery(false);
                  lastVoiceTranscriptRef.current = spokenText;
                  setQueryText(spokenText);
                  void runParse(spokenText, "voice");
                }}
                onVoiceActivityStart={clearError}
                parseErrorMessage={phase === "error" ? errorMessage : null}
              />
            </View>
          ) : (!resolution || editingQuery || phase === "error") && phase !== "parsing" ? (
            <View style={styles.textEntry}>
              <TextSearchComposer
                errorMessage={phase === "error" ? errorMessage : null}
                isBusy={isBusy}
                onChangeQuery={handleChangeQueryText}
                onRetry={() => {
                  void runParse(queryText, "text");
                }}
                onSubmit={() => {
                  setEditingQuery(false);
                  void runParse(queryText, "text");
                }}
                query={queryText}
              />
            </View>
          ) : null}
          {phase === "parsing" ? (
            <PreparingSearch />
          ) : resolution && summaryText && !editingQuery && phase !== "error" ? (
            <CriteriaReviewPanel
              canRestore={canRestore}
              chips={chips}
              groups={criteriaGroups}
              ctaLabel={ctaLabel}
              externalOpenError={externalOpenError}
              isBusy={isBusy}
              isOpeningExternal={phase === "opening_external"}
              onEditQuery={() => setEditingQuery(true)}
              onPressOpenExternal={() => {
                void openExternalResult();
              }}
              onRemoveCriterion={(id) => {
                void removeCriterion(id);
              }}
              onRemoveOrOption={(id, option) => {
                void removeOrOption(id, option);
              }}
              onRestoreLast={() => {
                void restoreLastRemoved();
              }}
              onUpdatePriceRange={(id, min, max) => {
                void updatePriceRange(id, min, max);
              }}
              rawQuery={intent?.raw_query}
              resolveError={phase === "reviewing" ? errorMessage : null}
              resolution={resolution}
              summaryText={summaryText}
              warnings={warnings}
            />
          ) : null}
        </ScrollView>
      </KeyboardAvoidingView>
      {resolution && !editingQuery ? (
        <Pressable
          testID="edit-search-query"
          accessibilityRole="button"
          accessibilityLabel="Aramanı düzenle"
          onPress={() => setEditingQuery(true)}
          style={styles.backLink}
        >
          <Text style={{ color: palette.textSecondary, fontSize: 12 }}>Aramanı düzenle</Text>
        </Pressable>
      ) : null}
      <MoreMenuModal
        visible={menuOpen}
        onClose={() => setMenuOpen(false)}
        onReplayHistoryItem={(entry) => {
          setMenuOpen(false);
          router.replace({ pathname: "/search", params: { mode: "text", replayId: entry.id } });
        }}
      />
    </SearchSurface>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  content: { flexGrow: 1, paddingBottom: 12 },
  voice: { flex: 1, justifyContent: "center" },
  textEntry: { flex: 1, justifyContent: "center", paddingVertical: 24 },
  backLink: {
    alignSelf: "center",
    paddingHorizontal: 18,
    paddingTop: 10,
    paddingBottom: 4,
    minHeight: 40,
    justifyContent: "center",
  },
});
