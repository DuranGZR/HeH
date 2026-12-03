import { useIsFocused, useRouter } from "expo-router";
import { useEffect, useRef, useState } from "react";
import {
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import {
  VoiceEntry,
  TextSearchComposer,
  canSubmitSearchQuery,
  type HomeInputMode,
} from "@/features/search";
import {
  ModeSwitch,
  Reveal,
  SearchHeader,
  SearchSurface,
  visuallyHidden,
} from "@/features/search/components/SearchSurface";
import { SEARCH_METRICS, useHehTheme } from "@/theme";
import { useLocalStore } from "@/services/storage";

export default function HomeScreen() {
  const router = useRouter();
  const { layout } = useHehTheme();
  const { isReady, settings } = useLocalStore();
  const userTouchedModeRef = useRef(false);
  const [inputMode, setInputMode] = useState<HomeInputMode>(settings.defaultInputMode);
  const [queryText, setQueryText] = useState("");
  const isFocused = useIsFocused();
  const [voiceSession, setVoiceSession] = useState(0);
  const [textFocusRequest, setTextFocusRequest] = useState(0);
  const [recording, setRecording] = useState(false);
  const [keyboardVisible, setKeyboardVisible] = useState(false);
  useEffect(() => {
    const show = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow",
      () => setKeyboardVisible(true),
    );
    const hide = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide",
      () => setKeyboardVisible(false),
    );
    return () => {
      show.remove();
      hide.remove();
    };
  }, []);

  useEffect(() => {
    if (isReady && !userTouchedModeRef.current) {
      setInputMode(settings.defaultInputMode);
    }
  }, [isReady, settings.defaultInputMode]);

  const submit = (): void => {
    if (canSubmitSearchQuery(queryText)) {
      Keyboard.dismiss();
      router.push({ pathname: "/search", params: { mode: "text", q: queryText.trim() } });
    }
  };

  return (
    <SearchSurface testID="home-screen">
      <SearchHeader
        onMore={() => {
          Keyboard.dismiss();
          router.push("/more");
        }}
      />
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        style={styles.body}
      >
        {inputMode === "voice" ? (
          <ScrollView
            keyboardShouldPersistTaps="handled"
            style={{ marginHorizontal: -layout.horizontalPadding }}
            contentContainerStyle={styles.hero}
            showsVerticalScrollIndicator={false}
          >
            <Reveal key="voice" direction="right" style={{ width: "100%", flexGrow: 1 }}>
              <VoiceEntry
                key={voiceSession}
                isActive={isFocused}
                onActiveChange={setRecording}
                onTranscriptDraft={setQueryText}
                startButtonTestID="home-voice-button"
                onTranscriptReady={(text) => {
                  setVoiceSession((current) => current + 1);
                  router.push({
                    pathname: "/search",
                    params: { mode: "text", q: text, source: "voice" },
                  });
                }}
                onSwitchToText={(prefill) => {
                  if (prefill) setQueryText(prefill);
                  userTouchedModeRef.current = true;
                  setTextFocusRequest((current) => current + 1);
                  setInputMode("text");
                }}
              />
            </Reveal>
          </ScrollView>
        ) : (
          <ScrollView
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={styles.composer}
            showsVerticalScrollIndicator={false}
          >
            <Reveal key="text" direction="left" style={{ width: "100%" }}>
              <TextSearchComposer
                autoFocus={textFocusRequest > 0}
                focusRequest={textFocusRequest}
                onChangeQuery={setQueryText}
                onSubmit={submit}
                query={queryText}
              />
            </Reveal>
          </ScrollView>
        )}
      </KeyboardAvoidingView>
      <Text style={visuallyHidden} testID="home-voice-consent-note">
        Mikrofon yalnızca sen dokunduğunda açılır.
      </Text>
      {!keyboardVisible ? (
        <View style={{ height: SEARCH_METRICS.modeHeight }}>
          {!recording ? (
            <ModeSwitch
              mode={inputMode}
              onText={() => {
                userTouchedModeRef.current = true;
                setTextFocusRequest((current) => current + 1);
                setInputMode("text");
              }}
              onVoice={() => {
                userTouchedModeRef.current = true;
                setInputMode("voice");
              }}
            />
          ) : null}
        </View>
      ) : null}
    </SearchSurface>
  );
}

const styles = StyleSheet.create({
  body: { flex: 1 },
  hero: { flexGrow: 1, alignItems: "center", justifyContent: "center", paddingBottom: 0 },
  composer: { flexGrow: 1, justifyContent: "center", paddingBottom: 32 },
});
