import { useRouter } from "expo-router";
import { useEffect, useRef, useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, View } from "react-native";

import {
  MoreMenuModal,
  TextSearchComposer,
  canSubmitSearchQuery,
  type HomeInputMode,
} from "@/features/search";
import {
  MicrophoneOrbit,
  ModeSwitch,
  Reveal,
  SearchHeader,
  SearchSurface,
  visuallyHidden,
} from "@/features/search/components/SearchSurface";
import { useLocalStore } from "@/services/storage";

export default function HomeScreen() {
  const router = useRouter();
  const { isReady, settings } = useLocalStore();
  const userTouchedModeRef = useRef(false);
  const [inputMode, setInputMode] = useState<HomeInputMode>(settings.defaultInputMode);
  const [queryText, setQueryText] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (isReady && !userTouchedModeRef.current) {
      setInputMode(settings.defaultInputMode);
    }
  }, [isReady, settings.defaultInputMode]);

  const submit = (): void => {
    if (canSubmitSearchQuery(queryText)) {
      router.push({ pathname: "/search", params: { mode: "text", q: queryText.trim() } });
    }
  };

  return (
    <SearchSurface testID="home-screen">
      <SearchHeader onMore={() => setMenuOpen(true)} />
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        style={styles.body}
      >
        {inputMode === "voice" ? (
          <Reveal key="voice" direction="right" style={styles.hero}>
            <View pointerEvents="none" style={visuallyHidden}>
              <Text>Söyle, aradığını hemen bul.</Text>
              <Text testID="home-voice-consent-note">
                Mikrofon yalnızca sen dokunduğunda açılır.
              </Text>
            </View>
            <MicrophoneOrbit
              onPress={() => router.push({ pathname: "/search", params: { mode: "voice" } })}
            />
          </Reveal>
        ) : (
          <ScrollView
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={styles.composer}
            showsVerticalScrollIndicator={false}
          >
            <Reveal key="text" direction="left" style={{ width: "100%" }}>
              <TextSearchComposer
                onChangeQuery={setQueryText}
                onSubmit={submit}
                query={queryText}
              />
            </Reveal>
          </ScrollView>
        )}
      </KeyboardAvoidingView>
      <ModeSwitch
        mode={inputMode}
        onText={() => {
          userTouchedModeRef.current = true;
          setInputMode("text");
        }}
        onVoice={() => {
          userTouchedModeRef.current = true;
          setInputMode("voice");
        }}
      />
      <MoreMenuModal
        visible={menuOpen}
        onClose={() => setMenuOpen(false)}
        onReplayHistoryItem={(entry) => {
          setMenuOpen(false);
          router.push({ pathname: "/search", params: { mode: "text", replayId: entry.id } });
        }}
      />
    </SearchSurface>
  );
}

const styles = StyleSheet.create({
  body: { flex: 1 },
  hero: { flex: 1, alignItems: "center", justifyContent: "center", paddingBottom: 36 },
  composer: { flexGrow: 1, justifyContent: "center", paddingBottom: 32 },
});
