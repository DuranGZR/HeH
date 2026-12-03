import { useEffect, useRef, useState } from "react";
import { useIsFocused, useRouter } from "expo-router";
import {
  Animated,
  BackHandler,
  Easing,
  Linking,
  Platform,
  PanResponder,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { HehIcon, type HehIconName } from "@/components/HehIcon";
import { useLocalStore } from "@/services/storage";
import { SEARCH_METRICS, useHehTheme, type ThemeMode } from "@/theme";
import { GlassIconButton, SearchSurface, WEB_GLASS_BLUR } from "./SearchSurface";
import { groupHistoryByDay } from "../historyPresentation";
import { ConfirmAction } from "./ConfirmAction";
export type MenuPage = "menu" | "settings" | "history" | "privacy";

export function MoreSheet() {
  const router = useRouter();
  const focused = useIsFocused();
  const { palette, layout, reducedMotion, motion } = useHehTheme();
  const [progress] = useState(() => new Animated.Value(reducedMotion ? 1 : 0));
  const closing = useRef(false);
  const gestureMoved = useRef(false);
  const [dragOffset] = useState(() => new Animated.Value(0));
  const [openError, setOpenError] = useState<string | null>(null);
  useEffect(() => {
    const animation = Animated.timing(progress, {
      toValue: 1,
      duration: motion.normalMs,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [progress, motion.normalMs]);
  const close = () => {
    if (closing.current) return;
    closing.current = true;
    const finish = () => {
      if (router.canGoBack()) router.back();
      else router.replace("/");
    };
    if (reducedMotion) {
      finish();
      return;
    }
    Animated.timing(progress, {
      toValue: 0,
      duration: motion.normalMs,
      easing: Easing.in(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    }).start(({ finished }) => {
      if (finished) finish();
      else closing.current = false;
    });
  };
  const resetDrag = () =>
    Animated.timing(dragOffset, {
      toValue: 0,
      duration: motion.normalMs,
      useNativeDriver: Platform.OS !== "web",
    }).start();
  // eslint-disable-next-line react-hooks/refs -- PanResponder stores callbacks; refs are read only when gesture handlers execute.
  const handleDrag = PanResponder.create({
    onStartShouldSetPanResponderCapture: () => true,
    onPanResponderGrant: () => {
      gestureMoved.current = false;
    },
    onPanResponderMove: (_event, gesture) => {
      if (Math.abs(gesture.dy) > 8 || Math.abs(gesture.dx) > 8) gestureMoved.current = true;
      dragOffset.setValue(Math.max(0, gesture.dy));
    },
    onPanResponderRelease: (_event, gesture) => {
      if (!gestureMoved.current || gesture.dy > 72 || (gesture.dy > 24 && gesture.vy > 0.8))
        close();
      else resetDrag();
    },
    onPanResponderTerminate: () => {
      gestureMoved.current = true;
      resetDrag();
    },
  });
  useEffect(() => {
    const back = BackHandler.addEventListener("hardwareBackPress", () => {
      if (!focused) return false;
      close();
      return true;
    });
    return () => back.remove();
  });
  const row = (icon: HehIconName, label: string, page: Exclude<MenuPage, "menu">) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      testID={`more-item-${page}`}
      onPress={() => router.push(`/more/${page}`)}
      style={[
        styles.row,
        {
          minHeight: SEARCH_METRICS.rowHeight,
          borderBottomWidth: StyleSheet.hairlineWidth,
          borderBottomColor: palette.borderSubtle,
        },
      ]}
    >
      <HehIcon name={icon} size={22} color={palette.textPrimary} />
      <Text style={[styles.rowText, { color: palette.textPrimary, fontSize: 17 }]}>{label}</Text>
      <HehIcon name="next" size={18} color={palette.textSecondary} />
    </Pressable>
  );
  return (
    <View
      accessibilityViewIsModal
      testID="more-menu-page"
      style={{ flex: 1, justifyContent: "flex-end" }}
    >
      <Animated.View
        style={[
          StyleSheet.absoluteFill,
          WEB_GLASS_BLUR,
          { backgroundColor: palette.sheetBackdrop, opacity: progress },
        ]}
      >
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Menüyü kapat"
          testID="more-menu-backdrop"
          onPress={close}
          style={{ flex: 1 }}
        />
      </Animated.View>
      <Animated.View
        testID="more-menu-sheet"
        style={{
          maxHeight: Math.max(240, layout.height - 80),
          flexShrink: 1,
          backgroundColor: palette.sheetSurface,
          borderTopLeftRadius: 32,
          borderCurve: "continuous",
          borderTopRightRadius: 32,
          paddingHorizontal: 24,
          transform: [
            {
              translateY: Animated.add(
                progress.interpolate({
                  inputRange: [0, 1],
                  outputRange: [layout.height * 0.75, 0],
                }),
                dragOffset,
              ),
            },
          ],
        }}
      >
        <ScrollView
          bounces={false}
          style={{ flexGrow: 0 }}
          contentContainerStyle={{ paddingBottom: 12 }}
        >
          <SafeAreaView
            edges={["bottom"]}
            style={{ paddingBottom: Platform.OS === "web" ? 24 : 0 }}
          >
            <View testID="more-menu-drag-handle" {...handleDrag.panHandlers}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Menüyü kapat"
                testID="more-menu-close"
                onPress={(event) => {
                  if (
                    !gestureMoved.current ||
                    ("detail" in event.nativeEvent && event.nativeEvent.detail === 0)
                  )
                    close();
                }}
                onAccessibilityTap={close}
                accessibilityActions={[{ name: "activate", label: "Menüyü kapat" }]}
                onAccessibilityAction={(event) => {
                  if (event.nativeEvent.actionName === "activate") close();
                }}
                style={{ height: 44, alignItems: "center", paddingTop: 16 }}
              >
                <View
                  style={{
                    width: 40,
                    height: 4,
                    borderRadius: 2,
                    backgroundColor: palette.borderSubtle,
                  }}
                />
              </Pressable>
            </View>
            {row("clock", "Arama Geçmişi", "history")}
            {row("settings", "Ayarlar", "settings")}
            {row("info", "Hakkında", "privacy")}
            {openError ? (
              <Text accessibilityLiveRegion="polite" style={{ color: palette.textPrimary }}>
                {openError}
              </Text>
            ) : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Trendyol’u aç"
              onPress={() => {
                void Linking.openURL("https://www.trendyol.com").catch(() =>
                  setOpenError("Trendyol açılamadı. Yeniden dene."),
                );
              }}
              style={[styles.row, { marginTop: 16, marginBottom: 0 }]}
            >
              <HehIcon name="bag" size={22} color={palette.textPrimary} />
              <Text style={[styles.rowText, { color: palette.textPrimary }]}>Trendyol’u Aç</Text>
              <HehIcon name="external" size={18} color={palette.textPrimary} />
            </Pressable>
          </SafeAreaView>
        </ScrollView>
      </Animated.View>
    </View>
  );
}

export function MoreScreen({ page = "menu" }: { readonly page?: MenuPage }) {
  const router = useRouter();
  const { palette, typography, mode } = useHehTheme();
  const { settings, history, storageError, updateSettings, clearAllHistory, deleteHistoryItem } =
    useLocalStore();
  const [themeOpen, setThemeOpen] = useState(false);
  const [deletion, setDeletion] = useState<{ id?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (page === "menu") return <MoreSheet />;
  const back = () => {
    if (router.canGoBack()) router.back();
    else router.replace("/more");
  };
  const requestDelete = (id?: string) => {
    setError(null);
    setDeletion(id === undefined ? {} : { id });
  };
  const confirm = async () => {
    if (!deletion || busy) return;
    setBusy(true);
    const result =
      deletion.id === undefined ? await clearAllHistory() : await deleteHistoryItem(deletion.id);
    setBusy(false);
    if (result !== null && result !== false) setDeletion(null);
    else setError("Kayıtlar silinemedi. Yeniden deneyebilir veya vazgeçebilirsin.");
  };
  const row = (
    icon: HehIconName,
    label: string,
    action: (() => void) | undefined,
    id: string,
    value?: string,
  ) => {
    const content = (
      <>
        <HehIcon name={icon} size={22} color={palette.textPrimary} />
        <View style={styles.rowBody}>
          <Text style={[typography.body, styles.rowText, { color: palette.textPrimary }]}>
            {label}
          </Text>
          {value ? (
            <Text
              style={[
                typography.caption,
                { color: palette.textSecondary, fontSize: 15, flexShrink: 1, textAlign: "right" },
              ]}
            >
              {value}
            </Text>
          ) : null}
          {action ? (
            <HehIcon name="next" size={18} color={palette.textMuted} />
          ) : (
            <View style={{ width: 18, height: 18 }} />
          )}
          <View
            pointerEvents="none"
            style={{
              position: "absolute",
              bottom: 0,
              left: 0,
              right: 0,
              height: StyleSheet.hairlineWidth,
              backgroundColor: palette.dividerSubtle,
            }}
          />
        </View>
      </>
    );
    return action ? (
      <Pressable
        testID={id}
        accessibilityRole="button"
        accessibilityLabel={label}
        onPress={action}
        style={({ pressed }) => [styles.row, { opacity: pressed ? 0.55 : 1 }]}
      >
        {content}
      </Pressable>
    ) : (
      <View testID={id} style={styles.row}>
        {content}
      </View>
    );
  };
  const themes: readonly ThemeMode[] = ["system", "light", "dark"];
  const labels = { system: "Sistem", light: "Açık", dark: "Koyu" };
  return (
    <SearchSurface testID={`more-${page}-screen`}>
      <View style={{ height: 56, justifyContent: "center" }}>
        <GlassIconButton icon="back" label="Menüye dön" testID="menu-page-back" onPress={back} />
      </View>
      <Text
        accessibilityRole="header"
        style={{
          fontSize: 32,
          fontWeight: "600",
          letterSpacing: -0.7,
          lineHeight: 40,
          color: palette.textPrimary,
          marginTop: 20,
          marginBottom: 24,
        }}
      >
        {page === "settings" ? "Ayarlar" : page === "history" ? "Arama Geçmişi" : "Hakkında"}
      </Text>
      <ScrollView
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={{ flexGrow: 1, paddingBottom: 24 }}
      >
        {page === "settings" ? (
          <View>
            {row(
              "mic",
              "Mikrofon İzinleri",
              () => {
                void Linking.openSettings().catch(() => setError("Cihaz ayarları açılamadı."));
              },
              "settings-microphone",
            )}
            {row("globe", "Dil", undefined, "settings-language", "Türkçe")}
            {row(
              "moon",
              "Tema",
              () => setThemeOpen((value) => !value),
              "settings-theme",
              labels[mode],
            )}
            {themeOpen ? (
              <View
                style={{
                  flexDirection: "row",
                  gap: 4,
                  padding: 4,
                  marginVertical: 12,
                  borderRadius: 16,
                  backgroundColor: palette.surfaceMuted,
                }}
              >
                {themes.map((theme) => (
                  <Pressable
                    key={theme}
                    accessibilityRole="button"
                    accessibilityLabel={`Tema: ${labels[theme]}`}
                    accessibilityState={{ selected: mode === theme }}
                    testID={`theme-option-${theme}`}
                    onPress={() => {
                      void updateSettings({ themeMode: theme });
                    }}
                    style={{
                      flex: 1,
                      minHeight: 48,
                      alignItems: "center",
                      justifyContent: "center",
                      borderRadius: 12,
                      backgroundColor: mode === theme ? palette.switchThumb : "transparent",
                    }}
                  >
                    <Text
                      style={[
                        typography.caption,
                        {
                          fontSize: 15,
                          fontWeight: mode === theme ? "600" : "400",
                          color: palette.textPrimary,
                        },
                      ]}
                    >
                      {labels[theme]}
                    </Text>
                  </Pressable>
                ))}
              </View>
            ) : null}
            {row("trash", "Geçmişi Temizle", () => requestDelete(), "settings-clear-history")}
          </View>
        ) : page === "history" ? (
          history.length === 0 ? (
            <View
              testID="history-empty-state"
              style={{ flex: 1, alignItems: "center", justifyContent: "center" }}
            >
              <Text style={{ color: palette.textSecondary }}>Henüz kayıtlı araman yok.</Text>
            </View>
          ) : (
            <View>
              {groupHistoryByDay(history).map((group) => (
                <View key={group.label} style={{ marginBottom: 20 }}>
                  <Text
                    accessibilityRole="header"
                    style={[
                      typography.caption,
                      {
                        fontWeight: "600",
                        color: palette.textSecondary,
                        marginTop: 12,
                        marginBottom: 8,
                        marginLeft: 36,
                      },
                    ]}
                  >
                    {group.label}
                  </Text>
                  {group.entries.map((entry) => (
                    <View
                      key={entry.id}
                      testID={`history-entry-${entry.id}`}
                      style={[
                        styles.row,
                        {
                          alignItems: "flex-start",
                        },
                      ]}
                    >
                      <View style={{ width: 22, paddingTop: 20, alignItems: "center" }}>
                        <HehIcon
                          name={entry.inputSource === "voice" ? "mic" : "keyboard"}
                          size={20}
                          color={palette.textMuted}
                        />
                      </View>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={`${entry.rawQuery} aramasını tekrar aç`}
                        testID={`history-replay-${entry.id}`}
                        onPress={() =>
                          router.dismissTo({
                            pathname: "/search",
                            params: { mode: "text", replayId: entry.id },
                          })
                        }
                        style={{ flex: 1, minWidth: 0, paddingVertical: 16 }}
                      >
                        <Text
                          style={[typography.body, { color: palette.textPrimary, lineHeight: 24 }]}
                        >
                          {entry.rawQuery}
                        </Text>
                        <Text
                          style={[
                            typography.caption,
                            { color: palette.textSecondary, marginTop: 4 },
                          ]}
                        >
                          {new Date(entry.createdAt).toLocaleDateString("tr-TR", {
                            day: "numeric",
                            month: "short",
                          })}
                        </Text>
                      </Pressable>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={`${entry.rawQuery} kaydını sil`}
                        testID={`history-delete-${entry.id}`}
                        onPress={() => requestDelete(entry.id)}
                        style={{
                          width: 48,
                          height: 48,
                          marginTop: 4,
                          alignItems: "center",
                          justifyContent: "center",
                        }}
                      >
                        <HehIcon name="trash" size={18} color={palette.textSecondary} />
                      </Pressable>
                      <View
                        pointerEvents="none"
                        style={{
                          position: "absolute",
                          bottom: 0,
                          left: 36,
                          right: 0,
                          height: StyleSheet.hairlineWidth,
                          backgroundColor: palette.dividerSubtle,
                        }}
                      />
                    </View>
                  ))}
                </View>
              ))}
            </View>
          )
        ) : (
          <View testID="about-content" style={{ gap: 24 }}>
            <Text
              style={{
                color: palette.textPrimary,
                fontSize: 48,
                fontWeight: "700",
                letterSpacing: -3,
              }}
            >
              heh.
            </Text>
            <Text style={{ fontSize: 15, lineHeight: 24, color: palette.textSecondary }}>
              Söyle, aradığını hemen bul.
            </Text>
            <Text style={{ fontSize: 14, lineHeight: 24, color: palette.textSecondary }}>
              HeH bağımsız bir Türkçe ürün arama asistanıdır. Trendyol’un resmî ürünü değildir. Ham
              ses HeH API’sine gönderilmez; cihazın konuşma hizmeti kendi sağlayıcısını
              kullanabilir. Arama metni kriterleri çözmek için API’ye gönderilir. Geçmiş yalnız bu
              cihazda tutulur; mevcut saklama süresi {settings.historyRetentionLimit} kayıt ve 30
              gündür.
            </Text>
          </View>
        )}
        {storageError || error ? (
          <Text
            testID="storage-notice"
            accessibilityLiveRegion="polite"
            style={{ color: palette.textPrimary, lineHeight: 22, marginTop: 16 }}
          >
            {storageError ?? error}
          </Text>
        ) : null}
      </ScrollView>
      <ConfirmAction
        visible={deletion !== null}
        busy={busy}
        errorMessage={error}
        title="Arama geçmişi silinsin mi?"
        message={
          deletion?.id
            ? "Bu kayıt cihazdan silinecek."
            : `${history.length} kayıt bu cihazdan kalıcı olarak silinecek.`
        }
        onCancel={() => setDeletion(null)}
        onConfirm={() => void confirm()}
      />
    </SearchSurface>
  );
}
const styles = StyleSheet.create({
  row: { minHeight: SEARCH_METRICS.rowHeight, flexDirection: "row", alignItems: "center", gap: 14 },
  rowBody: {
    flex: 1,
    minHeight: 64,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 12,
  },
  rowText: { flex: 1, flexShrink: 1, fontSize: 17, fontWeight: "400" },
});
