import { useEffect, useState } from "react";
import { useRouter } from "expo-router";
import {
  Animated,
  Easing,
  Linking,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type ViewStyle,
} from "react-native";

import { HehIcon, type HehIconName } from "@/components/HehIcon";
import {
  HISTORY_RETENTION_DAYS,
  RETENTION_LIMIT_OPTIONS,
  useLocalStore,
  type SearchHistoryEntry,
} from "@/services/storage";
import { useHehTheme, type ThemeMode } from "@/theme";

import {
  AnimatedCollapse,
  EditorialHeadline,
  GlassIconButton,
  Reveal,
  WEB_CARD_BLUR,
  WEB_GLASS_BLUR,
} from "./SearchSurface";

export interface MoreMenuModalProps {
  readonly visible: boolean;
  readonly onClose: () => void;
  readonly onReplayHistoryItem?: (entry: SearchHistoryEntry) => void;
}
const THEME_LABELS: Record<ThemeMode, string> = { system: "Sistem", light: "Açık", dark: "Koyu" };
const THEME_OPTIONS: readonly ThemeMode[] = ["system", "light", "dark"];
const INPUT_LABELS = { voice: "Ses", text: "Yazı" } as const;
type MenuPage = "menu" | "settings" | "history" | "privacy";

function formatHistoryDate(timestampMs: number): string {
  if (!timestampMs) return "";
  try {
    return new Intl.DateTimeFormat("tr-TR", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(timestampMs));
  } catch {
    return "";
  }
}

const WEB_BLUR_BACKDROP: ViewStyle | undefined =
  Platform.OS === "web" ? ({ backdropFilter: "blur(8px)" } as unknown as ViewStyle) : undefined;

export function MoreMenuModal({ visible, onClose, onReplayHistoryItem }: MoreMenuModalProps) {
  return visible ? (
    <MoreMenuContent onClose={onClose} onReplayHistoryItem={onReplayHistoryItem} />
  ) : null;
}

function MoreMenuContent({
  onClose,
  onReplayHistoryItem,
}: {
  readonly onClose: () => void;
  readonly onReplayHistoryItem?: (entry: SearchHistoryEntry) => void;
}) {
  const router = useRouter();
  const { palette, shadows, mode, setMode, isDark, reducedMotion, layout } = useHehTheme();
  const { settings, history, storageError, updateSettings, deleteHistoryItem, clearAllHistory } =
    useLocalStore();
  const [entrance] = useState(() => new Animated.Value(reducedMotion ? 1 : 0));
  const [pageExit] = useState(() => new Animated.Value(0));
  const [isPageLeaving, setIsPageLeaving] = useState(false);
  const [page, setPage] = useState<MenuPage>("menu");
  const [themeChoices, setThemeChoices] = useState(false);
  const [themeChevron] = useState(() => new Animated.Value(0));
  const [themeTrackWidth, setThemeTrackWidth] = useState(0);
  const [themeThumbX] = useState(() => new Animated.Value(0));
  const [notice, setNotice] = useState<string | null>(null);
  const desktop = Platform.OS === "web" && layout.width > 600;
  const activeThemeIndex = Math.max(0, THEME_OPTIONS.indexOf(mode));
  const themeSlotWidth = themeTrackWidth > 0 ? Math.max(0, (themeTrackWidth - 8) / 3) : 0;

  useEffect(() => {
    if (reducedMotion) return undefined;
    const animation = Animated.spring(entrance, {
      toValue: 1,
      damping: 26,
      stiffness: 230,
      mass: 0.95,
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [entrance, reducedMotion]);

  useEffect(() => {
    if (reducedMotion) {
      themeChevron.setValue(themeChoices ? 1 : 0);
      return undefined;
    }
    const animation = Animated.timing(themeChevron, {
      toValue: themeChoices ? 1 : 0,
      duration: 210,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [reducedMotion, themeChevron, themeChoices]);

  useEffect(() => {
    if (themeSlotWidth <= 0) return undefined;
    const targetX = activeThemeIndex * themeSlotWidth;
    if (reducedMotion) {
      themeThumbX.setValue(targetX);
      return undefined;
    }
    const animation = Animated.spring(themeThumbX, {
      toValue: targetX,
      damping: 22,
      stiffness: 240,
      mass: 0.9,
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [activeThemeIndex, reducedMotion, themeSlotWidth, themeThumbX]);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => {
      setNotice(null);
    }, 3200);
    return () => clearTimeout(timer);
  }, [notice]);

  const closeMenu = (): void => {
    if (reducedMotion) {
      onClose();
      return;
    }
    Animated.timing(entrance, {
      toValue: 0,
      duration: 210,
      easing: Easing.in(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    }).start(({ finished }) => {
      if (finished) onClose();
    });
  };

  const finishNavigate = (next: MenuPage): void => {
    setIsPageLeaving(false);
    pageExit.setValue(0);
    setNotice(null);
    setThemeChoices(false);
    setPage(next);
    if (next === "menu" && !reducedMotion) {
      entrance.setValue(0.68);
      Animated.spring(entrance, {
        toValue: 1,
        damping: 26,
        stiffness: 240,
        mass: 0.9,
        useNativeDriver: Platform.OS !== "web",
      }).start();
    }
  };

  const navigate = (next: MenuPage): void => {
    if (next === "menu" && page !== "menu" && !reducedMotion) {
      if (isPageLeaving) return;
      setIsPageLeaving(true);
      Animated.timing(pageExit, {
        toValue: 1,
        duration: 190,
        easing: Easing.inOut(Easing.cubic),
        useNativeDriver: Platform.OS !== "web",
      }).start(({ finished }) => {
        if (finished) {
          finishNavigate("menu");
        } else {
          setIsPageLeaving(false);
          pageExit.setValue(0);
        }
      });
      return;
    }
    finishNavigate(next);
  };

  const menuSheetRow = (
    icon: HehIconName,
    label: string,
    action: () => void,
    id: string,
    hideDivider = false,
  ) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={action}
      testID={id}
      style={({ pressed }) => [
        styles.row,
        {
          borderBottomWidth: hideDivider ? 0 : StyleSheet.hairlineWidth,
          borderBottomColor: palette.dividerSubtle,
          opacity: pressed ? 0.55 : 1,
        },
      ]}
    >
      <View style={styles.rowIconWrap}>
        <HehIcon name={icon} size={22} color={palette.textPrimary} strokeWidth={1.55} />
      </View>
      <Text style={[styles.rowLabel, { color: palette.textPrimary }]}>{label}</Text>
      <HehIcon name="next" size={18} color={palette.textSecondary} />
    </Pressable>
  );

  const settingsCardRow = (
    icon: HehIconName,
    label: string,
    action: () => void,
    id: string,
    options?: {
      readonly subtitle?: string;
      readonly value?: string;
      readonly valuePill?: boolean;
      readonly showChevron?: boolean;
      readonly chevronProgress?: Animated.Value;
      readonly hideDivider?: boolean;
      readonly role?: "button" | "switch";
      readonly checked?: boolean;
    },
  ) => {
    const showChevron = options?.showChevron ?? true;
    const role = options?.role ?? "button";
    return (
      <Pressable
        accessibilityRole={role}
        accessibilityLabel={label}
        accessibilityState={role === "switch" ? { checked: options?.checked } : undefined}
        onPress={action}
        testID={id}
        style={({ pressed }) => [
          styles.settingsRow,
          {
            borderBottomWidth: options?.hideDivider ? 0 : StyleSheet.hairlineWidth,
            borderBottomColor: palette.dividerSubtle,
            backgroundColor: pressed ? palette.surfaceMuted : "transparent",
          },
        ]}
      >
        <View
          style={[
            styles.settingsIconBadge,
            { backgroundColor: palette.surfaceMuted, borderColor: palette.hairlineRim },
          ]}
        >
          <HehIcon name={icon} size={18} color={palette.textPrimary} strokeWidth={1.55} />
        </View>
        <View style={styles.settingsLabelCol}>
          <Text style={[styles.settingsRowLabel, { color: palette.textPrimary }]}>{label}</Text>
          {options?.subtitle ? (
            <Text style={[styles.settingsSublabel, { color: palette.textMuted }]}>
              {options.subtitle}
            </Text>
          ) : null}
        </View>
        {options?.value ? (
          options.valuePill ? (
            <View
              style={[
                styles.valuePill,
                { backgroundColor: palette.surfaceMuted, borderColor: palette.hairlineRim },
              ]}
            >
              <Text style={[styles.valuePillText, { color: palette.textSecondary }]}>
                {options.value}
              </Text>
            </View>
          ) : (
            <Text style={[styles.settingsValue, { color: palette.textSecondary }]}>
              {options.value}
            </Text>
          )
        ) : null}
        {showChevron ? (
          options?.chevronProgress ? (
            <Animated.View
              style={{
                transform: [
                  {
                    rotate: options.chevronProgress.interpolate({
                      inputRange: [0, 1],
                      outputRange: ["0deg", "90deg"],
                    }),
                  },
                ],
              }}
            >
              <HehIcon name="next" size={17} color={palette.textMuted} />
            </Animated.View>
          ) : (
            <HehIcon name="next" size={17} color={palette.textMuted} />
          )
        ) : null}
      </Pressable>
    );
  };

  return (
    <Modal
      transparent
      visible
      animationType="none"
      onRequestClose={closeMenu}
      accessibilityViewIsModal
    >
      <Animated.View
        style={[
          styles.overlay,
          WEB_BLUR_BACKDROP,
          {
            backgroundColor:
              page === "menu" || isPageLeaving
                ? palette.sheetBackdrop
                : desktop
                  ? palette.desktopCanvas
                  : palette.background,
            paddingVertical: page !== "menu" && desktop ? (layout.height > 760 ? 20 : 10) : 0,
            opacity: entrance,
          },
        ]}
      >
        <View style={styles.bounds}>
          {page === "menu" ? (
            <>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Menüyü kapat"
                onPress={closeMenu}
                style={styles.backdrop}
                testID="more-menu-backdrop"
              />
              <Animated.View
                style={[
                  styles.sheet,
                  WEB_CARD_BLUR,
                  {
                    backgroundColor: palette.glassElevated,
                    borderTopColor: palette.glassRim,
                    borderLeftColor: palette.glassRim,
                    borderRightColor: palette.glassRim,
                    boxShadow: isDark
                      ? `0 -14px 42px ${palette.shadowColor}`
                      : "0 -12px 36px rgba(26, 34, 56, 0.16)",
                    maxHeight: layout.isShortHeight ? "80%" : "72%",
                    transform: [
                      {
                        translateY: entrance.interpolate({
                          inputRange: [0, 1],
                          outputRange: [layout.height * 0.45, 0],
                        }),
                      },
                    ],
                  },
                ]}
                testID="more-menu-sheet"
              >
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Menüyü kapat"
                  onPress={closeMenu}
                  style={styles.handleButton}
                  testID="more-menu-close"
                >
                  <View style={[styles.handle, { backgroundColor: palette.borderSubtle }]} />
                </Pressable>
                <View style={styles.menuRows}>
                  {menuSheetRow(
                    "clock",
                    "Arama Geçmişi",
                    () => navigate("history"),
                    "more-item-history",
                  )}
                  {menuSheetRow(
                    "settings",
                    "Ayarlar",
                    () => navigate("settings"),
                    "more-item-settings",
                  )}
                  {menuSheetRow(
                    "settings",
                    "Hesap ve Veriler",
                    () => {
                      onClose();
                      router.push("/account");
                    },
                    "more-item-account",
                  )}
                  {menuSheetRow(
                    "info",
                    "Hakkında",
                    () => navigate("privacy"),
                    "more-item-privacy",
                    true,
                  )}
                </View>
              </Animated.View>
            </>
          ) : (
            <Animated.View
              style={{
                flex: 1,
                opacity: pageExit.interpolate({ inputRange: [0, 1], outputRange: [1, 0] }),
                transform: reducedMotion
                  ? []
                  : [
                      {
                        translateX: pageExit.interpolate({
                          inputRange: [0, 1],
                          outputRange: [0, 36],
                        }),
                      },
                    ],
              }}
            >
              <Reveal
                key={page}
                direction="left"
                style={[
                  styles.page,
                  {
                    backgroundColor: palette.background,
                    paddingHorizontal: layout.horizontalPadding,
                  },
                  desktop
                    ? {
                        borderRadius: 34,
                        overflow: "hidden",
                        borderWidth: 1,
                        borderColor: palette.hairlineRim,
                        boxShadow: isDark
                          ? `0 24px 64px ${palette.shadowColor}`
                          : "0 20px 60px rgba(26, 34, 56, 0.14), 0 2px 10px rgba(26, 34, 56, 0.06)",
                      }
                    : null,
                ]}
                testID={`more-${page}-page`}
              >
                <ScrollView
                  showsVerticalScrollIndicator={false}
                  contentContainerStyle={[
                    styles.pageScrollContent,
                    { paddingTop: layout.isShortHeight ? 18 : Platform.OS === "web" ? 40 : 22 },
                  ]}
                >
                  <View style={styles.pageNavRow}>
                    <GlassIconButton
                      icon="back"
                      label="Menüye dön"
                      onPress={() => navigate("menu")}
                      testID="menu-page-back"
                    />
                  </View>

                  <EditorialHeadline
                    accent={
                      page === "settings"
                        ? "Ayarlar"
                        : page === "history"
                          ? "Arama Geçmişi"
                          : "Hakkında"
                    }
                    subtitle={
                      page === "settings"
                        ? "Görünüm, dil ve mikrofon tercihleri"
                        : page === "history"
                          ? "Cihaz içi arama kayıtları"
                          : "Sade Türkçe ürün arama asistanı"
                    }
                    style={styles.titleBlock}
                  />

                  {page === "settings" ? (
                    <View style={styles.settingsContainer}>
                      <View style={styles.sectionBlock}>
                        <Text style={[styles.sectionCaption, { color: palette.textMuted }]}>
                          Görünüm ve dil
                        </Text>
                        <View
                          style={[
                            styles.settingsCard,
                            shadows.card,
                            WEB_CARD_BLUR,
                            {
                              backgroundColor: palette.glassSurface,
                              borderColor: palette.glassRim,
                            },
                          ]}
                        >
                          {settingsCardRow(
                            "moon",
                            "Tema",
                            () => setThemeChoices(!themeChoices),
                            "settings-theme",
                            {
                              value: THEME_LABELS[mode],
                              chevronProgress: themeChevron,
                              hideDivider: !themeChoices,
                            },
                          )}
                          <AnimatedCollapse expanded={themeChoices} maxHeight={84}>
                            <View
                              style={[
                                styles.themeChoicesWrap,
                                { borderBottomColor: palette.dividerSubtle },
                              ]}
                            >
                              <View
                                onLayout={(event) => {
                                  const nextWidth = event.nativeEvent.layout.width;
                                  if (nextWidth > 0 && nextWidth !== themeTrackWidth) {
                                    if (themeTrackWidth === 0) {
                                      const initialSlot = Math.max(
                                        0,
                                        (nextWidth - 8) / THEME_OPTIONS.length,
                                      );
                                      themeThumbX.setValue(activeThemeIndex * initialSlot);
                                    }
                                    setThemeTrackWidth(nextWidth);
                                  }
                                }}
                                style={[
                                  styles.themeChoices,
                                  {
                                    backgroundColor: palette.switchTrack,
                                    borderWidth: 1,
                                    borderColor: palette.hairlineRim,
                                  },
                                ]}
                              >
                                {themeSlotWidth > 0 ? (
                                  <Animated.View
                                    pointerEvents="none"
                                    style={[
                                      styles.themeThumbIndicator,
                                      {
                                        width: themeSlotWidth,
                                        backgroundColor: palette.switchThumb,
                                        boxShadow: isDark
                                          ? "0 2px 8px rgba(9, 13, 24, 0.52)"
                                          : "0 2px 8px rgba(26, 34, 56, 0.22)",
                                        transform: [{ translateX: themeThumbX }],
                                      },
                                    ]}
                                  />
                                ) : null}
                                {THEME_OPTIONS.map((choice) => (
                                  <Pressable
                                    key={choice}
                                    accessibilityRole="button"
                                    accessibilityLabel={`Tema: ${THEME_LABELS[choice]}`}
                                    accessibilityState={{ selected: mode === choice }}
                                    testID={`theme-option-${choice}`}
                                    onPress={() => {
                                      setMode(choice);
                                      void updateSettings({ themeMode: choice });
                                    }}
                                    style={[
                                      styles.themeChoice,
                                      {
                                        backgroundColor:
                                          themeSlotWidth === 0 && mode === choice
                                            ? palette.switchThumb
                                            : "transparent",
                                      },
                                    ]}
                                  >
                                    <Text
                                      style={{
                                        color:
                                          mode === choice
                                            ? palette.switchActiveText
                                            : palette.switchInactiveText,
                                        fontSize: 13,
                                        fontWeight: mode === choice ? "600" : "500",
                                      }}
                                    >
                                      {THEME_LABELS[choice]}
                                    </Text>
                                  </Pressable>
                                ))}
                              </View>
                            </View>
                          </AnimatedCollapse>
                          {settingsCardRow(
                            "mic",
                            "Varsayılan Giriş",
                            () => {
                              const nextInput =
                                settings.defaultInputMode === "voice" ? "text" : "voice";
                              void updateSettings({ defaultInputMode: nextInput });
                              setNotice(
                                `Uygulama açılışında varsayılan giriş: ${INPUT_LABELS[nextInput]}.`,
                              );
                            },
                            "settings-default-input",
                            {
                              subtitle: "Ana ekranda açılacak başlangıç modu",
                              value: INPUT_LABELS[settings.defaultInputMode],
                              valuePill: true,
                              showChevron: false,
                            },
                          )}
                          <View style={styles.inputToggleRow}>
                            {(["voice", "text"] as const).map((choice) => {
                              const selected = settings.defaultInputMode === choice;
                              return (
                                <Pressable
                                  key={choice}
                                  accessibilityRole="button"
                                  accessibilityLabel={`Varsayılan giriş: ${INPUT_LABELS[choice]}`}
                                  accessibilityState={{ selected }}
                                  testID={`input-option-${choice}`}
                                  onPress={() => {
                                    void updateSettings({ defaultInputMode: choice });
                                  }}
                                  style={[
                                    styles.inputChoiceChip,
                                    {
                                      backgroundColor: selected
                                        ? palette.switchThumb
                                        : palette.switchTrack,
                                      borderColor: palette.hairlineRim,
                                    },
                                  ]}
                                >
                                  <Text
                                    style={{
                                      color: selected
                                        ? palette.switchActiveText
                                        : palette.switchInactiveText,
                                      fontSize: 13,
                                      fontWeight: selected ? "600" : "500",
                                    }}
                                  >
                                    {INPUT_LABELS[choice]}
                                  </Text>
                                </Pressable>
                              );
                            })}
                          </View>
                          {settingsCardRow(
                            "globe",
                            "Dil",
                            () => setNotice("Şu an yalnız Türkçe destekleniyor."),
                            "settings-language",
                            {
                              value: "Türkçe",
                              valuePill: true,
                              showChevron: false,
                              hideDivider: true,
                            },
                          )}
                        </View>
                      </View>

                      <View style={styles.sectionBlock}>
                        <Text style={[styles.sectionCaption, { color: palette.textMuted }]}>
                          İzin, geçmiş ve gizlilik
                        </Text>
                        <View
                          style={[
                            styles.settingsCard,
                            shadows.card,
                            WEB_CARD_BLUR,
                            {
                              backgroundColor: palette.glassSurface,
                              borderColor: palette.glassRim,
                            },
                          ]}
                        >
                          {settingsCardRow(
                            "mic",
                            "Mikrofon İzinleri",
                            () => {
                              if (Platform.OS === "web") {
                                setNotice(
                                  "Mikrofon iznini tarayıcı site ayarlarından yönetebilirsin.",
                                );
                              } else {
                                void Linking.openSettings().catch(() =>
                                  setNotice("Cihaz ayarları açılamadı."),
                                );
                              }
                            },
                            "settings-microphone",
                            { subtitle: "Yalnızca dokunduğunda açılır" },
                          )}
                          {settingsCardRow(
                            "clock",
                            "Arama Geçmişini Kaydet",
                            () => {
                              const next = !settings.historyEnabled;
                              void updateSettings({ historyEnabled: next }).then((saved) => {
                                if (!saved) return;
                                setNotice(
                                  next
                                    ? "Arama geçmişi yalnız bu cihazda saklanacak."
                                    : "Yeni aramalar kaydedilmeyecek.",
                                );
                              });
                            },
                            "settings-history-toggle",
                            {
                              role: "switch",
                              checked: settings.historyEnabled,
                              subtitle: settings.historyEnabled
                                ? "Aramalar cihazda çevrimdışı da görüntülenir"
                                : "Kayıt kapalı; yeni aramalar tutulmaz",
                              value: settings.historyEnabled ? "Açık" : "Kapalı",
                              valuePill: true,
                              showChevron: false,
                            },
                          )}
                          {settingsCardRow(
                            "settings",
                            "Saklama Sınırı",
                            () => {
                              const currentIdx = RETENTION_LIMIT_OPTIONS.indexOf(
                                settings.historyRetentionLimit,
                              );
                              const nextLimit =
                                RETENTION_LIMIT_OPTIONS[
                                  (currentIdx + 1) % RETENTION_LIMIT_OPTIONS.length
                                ];
                              void updateSettings({ historyRetentionLimit: nextLimit }).then(
                                (saved) => {
                                  if (saved)
                                    setNotice(
                                      `Saklama sınırı son ${nextLimit} arama olarak ayarlandı.`,
                                    );
                                },
                              );
                            },
                            "settings-retention-limit",
                            {
                              subtitle: `${HISTORY_RETENTION_DAYS} günü veya kayıt sınırını aşan aramalar silinir`,
                              value: `Son ${settings.historyRetentionLimit}`,
                              valuePill: true,
                              showChevron: false,
                            },
                          )}
                          {settingsCardRow(
                            "trash",
                            "Geçmişi Temizle",
                            () => {
                              void clearAllHistory().then((removed) => {
                                if (removed === null) return;
                                setNotice(
                                  removed > 0
                                    ? `${removed} kayıtlı arama cihazdan silindi.`
                                    : "Temizlenecek kayıtlı arama yok.",
                                );
                              });
                            },
                            "settings-clear-history",
                            {
                              subtitle:
                                history.length > 0
                                  ? `Cihazda ${history.length} kayıtlı arama var`
                                  : "Cihazda kayıtlı arama yok",
                              value: history.length > 0 ? `${history.length}` : undefined,
                              valuePill: true,
                              showChevron: false,
                              hideDivider: true,
                            },
                          )}
                        </View>
                      </View>

                      <Text style={[styles.settingsFooterNote, { color: palette.textMuted }]}>
                        heh. · misafir kullanım, hesap gerektirmez
                      </Text>
                    </View>
                  ) : page === "history" ? (
                    history.length === 0 ? (
                      <View style={styles.empty} testID="more-menu-notice">
                        <View
                          style={[
                            styles.emptyIconCircle,
                            {
                              backgroundColor: palette.surfaceMuted,
                              borderColor: palette.hairlineRim,
                            },
                          ]}
                        >
                          <HehIcon name="clock" size={28} color={palette.textSecondary} />
                        </View>
                        <Text style={[styles.emptyTitle, { color: palette.textPrimary }]}>
                          Henüz kayıtlı araman yok.
                        </Text>
                        <Text style={[styles.emptyDesc, { color: palette.textSecondary }]}>
                          {settings.historyEnabled
                            ? "Arama yaptığında kayıtlar yalnız bu cihazda saklanır."
                            : "Arama geçmişi kaydı Ayarlar'dan kapatıldı."}
                        </Text>
                      </View>
                    ) : (
                      <View style={styles.historyContainer} testID="more-menu-notice">
                        <View style={styles.historyHeaderRow}>
                          <Text
                            style={[styles.historyHeaderMeta, { color: palette.textSecondary }]}
                          >
                            {history.length} kayıt · cihaz içi
                          </Text>
                          <Pressable
                            accessibilityRole="button"
                            accessibilityLabel="Tüm geçmişi temizle"
                            testID="history-clear-all"
                            onPress={() => {
                              void clearAllHistory().then((removed) => {
                                if (removed !== null && removed > 0) {
                                  setNotice(`${removed} kayıtlı arama silindi.`);
                                }
                              });
                            }}
                            style={({ pressed }) => [
                              styles.clearAllButton,
                              {
                                backgroundColor: palette.surfaceMuted,
                                borderColor: palette.hairlineRim,
                                opacity: pressed ? 0.6 : 1,
                              },
                            ]}
                          >
                            <Text style={[styles.clearAllText, { color: palette.textPrimary }]}>
                              Tümünü temizle
                            </Text>
                          </Pressable>
                        </View>
                        <Text style={[styles.historyHint, { color: palette.textMuted }]}>
                          Kayıtlı aramalar açılırken güncel filtre kurallarıyla yeniden çözülür.
                        </Text>
                        <View style={styles.historyList}>
                          {history.map((entry) => {
                            const formattedDate = formatHistoryDate(entry.createdAt);
                            return (
                              <View
                                key={entry.id}
                                testID={`history-entry-${entry.id}`}
                                style={[
                                  styles.historyCard,
                                  shadows.card,
                                  WEB_CARD_BLUR,
                                  {
                                    backgroundColor: palette.glassSurface,
                                    borderColor: palette.glassRim,
                                  },
                                ]}
                              >
                                <Pressable
                                  accessibilityRole="button"
                                  accessibilityLabel={`${entry.rawQuery} aramasını tekrar aç`}
                                  testID={`history-replay-${entry.id}`}
                                  onPress={() => onReplayHistoryItem?.(entry)}
                                  style={({ pressed }) => [
                                    styles.historyCardMain,
                                    { opacity: pressed ? 0.65 : 1 },
                                  ]}
                                >
                                  <View style={styles.historyTopRow}>
                                    <HehIcon
                                      name={entry.inputSource === "voice" ? "mic" : "keyboard"}
                                      size={14}
                                      color={palette.textSecondary}
                                    />
                                    <Text
                                      numberOfLines={2}
                                      style={[styles.historyQuery, { color: palette.textPrimary }]}
                                    >
                                      {entry.rawQuery}
                                    </Text>
                                  </View>
                                  <Text
                                    numberOfLines={2}
                                    style={[
                                      styles.historySummary,
                                      { color: palette.textSecondary },
                                    ]}
                                  >
                                    {entry.summaryText}
                                  </Text>
                                  <Text style={[styles.historyMeta, { color: palette.textMuted }]}>
                                    {formattedDate ? `${formattedDate} · ` : ""}
                                    Sözlük {entry.mappingVersion}
                                  </Text>
                                </Pressable>
                                <Pressable
                                  accessibilityRole="button"
                                  accessibilityLabel={`${entry.rawQuery} kaydını sil`}
                                  testID={`history-delete-${entry.id}`}
                                  onPress={() => {
                                    void deleteHistoryItem(entry.id);
                                  }}
                                  style={({ pressed }) => [
                                    styles.historyDeleteBtn,
                                    { opacity: pressed ? 0.55 : 1 },
                                  ]}
                                >
                                  <HehIcon name="trash" size={16} color={palette.textSecondary} />
                                </Pressable>
                              </View>
                            );
                          })}
                        </View>
                      </View>
                    )
                  ) : (
                    <View style={styles.about} testID="more-menu-notice">
                      <Text style={[styles.wordmark, { color: palette.textPrimary }]}>heh.</Text>
                      <Text style={[styles.aboutSlogan, { color: palette.textSecondary }]}>
                        Söyle, aradığını hemen bul.
                      </Text>
                      <View
                        style={[
                          styles.aboutCard,
                          shadows.card,
                          WEB_CARD_BLUR,
                          {
                            backgroundColor: palette.glassSurface,
                            borderColor: palette.glassRim,
                          },
                        ]}
                      >
                        <Text style={[styles.description, { color: palette.textSecondary }]}>
                          heh. misafir kullanımlı bağımsız bir Türkçe arama asistanıdır. Trendyol’un
                          resmî ürünü değildir. Sesli arama yalnız sen dokunduğunda başlar; ham ses
                          heh. API'sine gönderilmez; cihazın konuşma hizmeti kendi sağlayıcısını
                          kullanabilir. Cihaz geçmişi Ayarlar’dan kapatılabilir veya silinebilir.
                          Hesap ve bulut senkronizasyonu henüz kullanıma açık değildir. Arama metni
                          kriterleri çözmek için heh. API'sine gönderilir; eğitim verisine otomatik
                          eklenmez. Trendyol'a geçişi onayladığında bağlantıdaki arama bilgileri
                          Trendyol ile paylaşılır. Cihaz geçmişi en fazla 30 gün tutulur; dışa
                          aktardığın kopyalar seçtiğin uygulamada kalabilir. Eski kayıtlar açılırken
                          güncel filtre doğrulamasıyla yeniden çözülür.
                        </Text>
                      </View>
                    </View>
                  )}
                </ScrollView>
              </Reveal>
            </Animated.View>
          )}
          {notice || storageError ? (
            <View
              style={[
                styles.notice,
                shadows.elevated,
                WEB_GLASS_BLUR,
                {
                  backgroundColor: palette.glassElevated,
                  borderColor: palette.glassRim,
                },
              ]}
              testID="more-menu-notice"
              accessibilityLiveRegion="polite"
            >
              <HehIcon name="info" size={16} color={palette.textSecondary} />
              <Text
                accessibilityLiveRegion="polite"
                testID="storage-notice"
                style={[styles.noticeText, { color: palette.textPrimary }]}
              >
                {storageError ?? notice}
              </Text>
            </View>
          ) : null}
        </View>
      </Animated.View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: { flex: 1, alignItems: "center" },
  bounds: { flex: 1, width: "100%", maxWidth: 430, justifyContent: "flex-end" },
  backdrop: { flex: 1 },
  sheet: {
    borderTopLeftRadius: 32,
    borderTopRightRadius: 32,
    borderTopWidth: 1,
    borderLeftWidth: 1,
    borderRightWidth: 1,
    paddingHorizontal: 24,
    paddingBottom: 28,
    overflow: "hidden",
  },
  handleButton: { height: 40, alignItems: "center", justifyContent: "flex-start", paddingTop: 14 },
  handle: { width: 44, height: 4, borderRadius: 2 },
  menuRows: { marginTop: 4 },
  row: {
    minHeight: 68,
    flexDirection: "row",
    alignItems: "center",
    gap: 14,
  },
  rowIconWrap: { width: 28, alignItems: "center" },
  rowLabel: { flex: 1, fontSize: 17, fontWeight: "500", letterSpacing: -0.2 },
  page: { flex: 1 },
  pageScrollContent: {
    flexGrow: 1,
    paddingBottom: 40,
  },
  pageNavRow: {
    height: 48,
    justifyContent: "center",
  },
  titleBlock: { marginTop: 12, marginBottom: 22 },
  settingsContainer: { flex: 1, gap: 22 },
  sectionBlock: { gap: 8 },
  sectionCaption: { fontSize: 12, fontWeight: "600", paddingHorizontal: 6 },
  settingsCard: {
    borderRadius: 24,
    borderWidth: 1,
    overflow: "hidden",
  },
  settingsRow: {
    minHeight: 64,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
  },
  settingsIconBadge: {
    width: 34,
    height: 34,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  settingsLabelCol: { flex: 1, gap: 2 },
  settingsRowLabel: { fontSize: 15, fontWeight: "500", letterSpacing: -0.2 },
  settingsSublabel: { fontSize: 12, lineHeight: 16 },
  settingsValue: { fontSize: 14 },
  valuePill: {
    borderRadius: 9999,
    borderWidth: 1,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  valuePillText: { fontSize: 12, fontWeight: "500" },
  themeChoicesWrap: {
    paddingHorizontal: 14,
    paddingTop: 4,
    paddingBottom: 14,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  themeChoices: {
    position: "relative",
    flexDirection: "row",
    gap: 4,
    padding: 4,
    borderRadius: 9999,
  },
  themeThumbIndicator: {
    position: "absolute",
    top: 4,
    bottom: 4,
    left: 4,
    borderRadius: 9999,
  },
  themeChoice: {
    flex: 1,
    minHeight: 38,
    borderRadius: 9999,
    alignItems: "center",
    justifyContent: "center",
    zIndex: 1,
  },
  settingsFooterNote: {
    marginTop: "auto",
    paddingTop: 16,
    textAlign: "center",
    fontSize: 12,
  },
  inputToggleRow: {
    flexDirection: "row",
    gap: 8,
    paddingHorizontal: 14,
    paddingBottom: 12,
  },
  inputChoiceChip: {
    flex: 1,
    minHeight: 38,
    borderRadius: 9999,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  historyContainer: { flex: 1, gap: 12 },
  historyHeaderRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 4,
  },
  historyHeaderMeta: { fontSize: 13, fontWeight: "500" },
  clearAllButton: {
    borderRadius: 9999,
    borderWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  clearAllText: { fontSize: 12, fontWeight: "600" },
  historyHint: { fontSize: 12, lineHeight: 17, paddingHorizontal: 4 },
  historyList: { gap: 10 },
  historyCard: {
    borderRadius: 20,
    borderWidth: 1,
    flexDirection: "row",
    alignItems: "center",
    paddingLeft: 14,
    paddingRight: 8,
    paddingVertical: 12,
    gap: 8,
  },
  historyCardMain: { flex: 1, gap: 4 },
  historyTopRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  historyQuery: { flex: 1, fontSize: 15, fontWeight: "600", letterSpacing: -0.2 },
  historySummary: { fontSize: 12, lineHeight: 17 },
  historyMeta: { fontSize: 11 },
  historyDeleteBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: "center",
    justifyContent: "center",
  },
  empty: { flex: 1, justifyContent: "center", alignItems: "center", gap: 12, paddingBottom: 72 },
  emptyIconCircle: {
    width: 64,
    height: 64,
    borderRadius: 32,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 4,
  },
  emptyTitle: { fontSize: 18, fontWeight: "600", letterSpacing: -0.3 },
  emptyDesc: { fontSize: 14, lineHeight: 21, textAlign: "center", maxWidth: 280 },
  description: { fontSize: 14, lineHeight: 22, textAlign: "left" },
  about: { marginTop: 12, gap: 10 },
  aboutSlogan: { fontSize: 15, marginBottom: 14 },
  aboutCard: {
    borderRadius: 24,
    borderWidth: 1,
    padding: 18,
  },
  wordmark: { fontSize: 48, fontWeight: "600", letterSpacing: -2.6 },
  notice: {
    position: "absolute",
    bottom: 24,
    left: 20,
    right: 20,
    paddingHorizontal: 16,
    paddingVertical: 14,
    borderRadius: 18,
    borderWidth: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  noticeText: { flex: 1, fontSize: 13, lineHeight: 19 },
});
