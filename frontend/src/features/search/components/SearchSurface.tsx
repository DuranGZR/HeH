import { useEffect, useState, type ComponentProps, type ReactNode } from "react";
import {
  Animated,
  Easing,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  View,
  type StyleProp,
  type ViewStyle,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { SearchOrb } from "./SearchOrb";

import { HehIcon, type HehIconName } from "@/components/HehIcon";
import { SEARCH_METRICS, useHehTheme } from "@/theme";

export const WEB_GLASS_BLUR: ViewStyle | undefined =
  Platform.OS === "web"
    ? ({ backdropFilter: "blur(14px)", WebkitBackdropFilter: "blur(14px)" } as unknown as ViewStyle)
    : undefined;

export const WEB_CARD_BLUR: ViewStyle | undefined =
  Platform.OS === "web"
    ? ({ backdropFilter: "blur(20px)", WebkitBackdropFilter: "blur(20px)" } as unknown as ViewStyle)
    : undefined;

export function SpringPressable({
  children,
  onPress,
  disabled = false,
  pressScale = 0.98,
  pressOpacity = 0.9,
  containerStyle,
  style,
  ...rest
}: Omit<ComponentProps<typeof Pressable>, "onPressIn" | "onPressOut"> & {
  readonly pressScale?: number;
  readonly pressOpacity?: number;
  readonly containerStyle?: StyleProp<ViewStyle>;
}) {
  const { reducedMotion, motion } = useHehTheme();
  const [scale] = useState(() => new Animated.Value(1));
  const [opacity] = useState(() => new Animated.Value(1));

  const animateTo = (nextScale: number, nextOpacity: number): void => {
    if (reducedMotion || disabled) {
      scale.setValue(1);
      opacity.setValue(1);
      return;
    }
    Animated.parallel([
      Animated.timing(scale, {
        toValue: nextScale,
        duration: motion.fastMs,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: Platform.OS !== "web",
      }),
      Animated.timing(opacity, {
        toValue: nextOpacity,
        duration: motion.fastMs,
        useNativeDriver: Platform.OS !== "web",
      }),
    ]).start();
  };

  return (
    <Animated.View
      style={[
        containerStyle,
        {
          opacity,
          transform: reducedMotion ? [] : [{ scale }],
        },
      ]}
    >
      <Pressable
        {...rest}
        disabled={disabled}
        onPress={onPress}
        onPressIn={() => animateTo(pressScale, pressOpacity)}
        onPressOut={() => animateTo(1, 1)}
        style={style}
      >
        {children}
      </Pressable>
    </Animated.View>
  );
}

export function GlassIconButton({
  icon,
  size = 48,
  disabled = false,
  label,
  onPress,
  testID,
  grouped = false,
}: {
  readonly icon: HehIconName;
  readonly size?: number;
  readonly disabled?: boolean;
  readonly label: string;
  readonly onPress: () => void;
  readonly testID?: string;
  readonly grouped?: boolean;
}) {
  const { palette, shadows } = useHehTheme();
  return (
    <SpringPressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      testID={testID}
      style={[
        !grouped && shadows.glass,
        {
          width: size,
          height: size,
          borderRadius: size / 2,
          borderCurve: "continuous",
          backgroundColor: grouped ? "transparent" : palette.glassSurface,
          alignItems: "center",
          justifyContent: "center",
          opacity: disabled ? 0.4 : 1,
        },
      ]}
    >
      <HehIcon name={icon} size={24} color={palette.textPrimary} />
    </SpringPressable>
  );
}

export const visuallyHidden = {
  position: "absolute",
  left: 0,
  top: 0,
  width: 1,
  height: 1,
  overflow: "hidden",
  opacity: 0,
} as const;

export type RevealDirection = "up" | "left" | "right";

export function Reveal({
  children,
  delay = 0,
  direction = "up",
  style,
  testID,
}: {
  readonly children: ReactNode;
  readonly delay?: number;
  readonly direction?: RevealDirection;
  readonly testID?: string;
  readonly style?: StyleProp<ViewStyle>;
}) {
  const { reducedMotion, motion } = useHehTheme();
  const [entry] = useState(() => new Animated.Value(reducedMotion ? 1 : 0));

  useEffect(() => {
    if (reducedMotion) {
      entry.setValue(1);
      return undefined;
    }
    const duration = motion.normalMs;
    const animation = Animated.timing(entry, {
      toValue: 1,
      duration,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [delay, direction, entry, reducedMotion, motion.normalMs]);

  const offset = direction === "up" ? 8 : direction === "left" ? 12 : -12;
  const animatedTransform =
    direction === "up"
      ? [{ translateY: entry.interpolate({ inputRange: [0, 1], outputRange: [offset, 0] }) }]
      : [{ translateX: entry.interpolate({ inputRange: [0, 1], outputRange: [offset, 0] }) }];

  return (
    <Animated.View
      testID={testID}
      style={[
        style,
        {
          opacity: entry,
          transform: reducedMotion ? [] : animatedTransform,
        },
      ]}
    >
      {children}
    </Animated.View>
  );
}

export function AnimatedCollapse({
  expanded,
  maxHeight = 180,
  children,
}: {
  readonly expanded: boolean;
  readonly maxHeight?: number;
  readonly children: ReactNode;
}) {
  const { reducedMotion, motion } = useHehTheme();
  const [mounted, setMounted] = useState(expanded);
  const [contentHeight, setContentHeight] = useState(maxHeight);
  const [progress] = useState(() => new Animated.Value(expanded ? 1 : 0));

  useEffect(() => {
    if (reducedMotion) {
      progress.setValue(expanded ? 1 : 0);
      return undefined;
    }
    if (expanded) {
      progress.stopAnimation();
      const anim = Animated.timing(progress, {
        toValue: 1,
        duration: motion.normalMs,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      });
      anim.start();
      return () => anim.stop();
    }
    progress.stopAnimation();
    const anim = Animated.timing(progress, {
      toValue: 0,
      duration: motion.normalMs,
      easing: Easing.in(Easing.cubic),
      useNativeDriver: false,
    });
    anim.start(({ finished }) => {
      if (finished) {
        setMounted(false);
      }
    });
    return () => anim.stop();
  }, [expanded, progress, reducedMotion, motion.normalMs]);

  if (expanded && !mounted) {
    setMounted(true);
  }

  if (reducedMotion) {
    return expanded ? <>{children}</> : null;
  }

  if (!expanded && !mounted) {
    return null;
  }

  return (
    <Animated.View
      style={{
        overflow: "hidden",
        opacity: progress,
        maxHeight: progress.interpolate({
          inputRange: [0, 1],
          outputRange: [0, contentHeight],
        }),
        transform: [
          {
            translateY: progress.interpolate({
              inputRange: [0, 1],
              outputRange: [-6, 0],
            }),
          },
        ],
      }}
    >
      <View
        onLayout={(event) => {
          const height = event.nativeEvent.layout.height;
          if (height > 0) setContentHeight(height);
        }}
        style={{ flexShrink: 0 }}
      >
        {children}
      </View>
    </Animated.View>
  );
}

export function SearchSurface({
  children,
  testID,
}: {
  readonly children: ReactNode;
  readonly testID?: string;
}) {
  const { palette, layout } = useHehTheme();
  return (
    <SafeAreaView
      edges={["top", "right", "bottom", "left"]}
      testID={testID}
      style={[styles.surface, { backgroundColor: palette.background }]}
    >
      <View
        testID="home-frame"
        style={[
          styles.frame,
          {
            paddingHorizontal: layout.horizontalPadding,
            paddingTop: Platform.OS === "web" ? (layout.isShortHeight ? 20 : 52) : 12,
            paddingBottom: Platform.OS === "web" ? (layout.isShortHeight ? 20 : 32) : 12,
          },
        ]}
      >
        {children}
      </View>
    </SafeAreaView>
  );
}

export function SearchHeader({
  onMore,
  onBack,
  onEditQuery,
  editingDisabled = false,
}: {
  readonly onMore: () => void;
  readonly onBack?: () => void;
  readonly onEditQuery?: () => void;
  readonly editingDisabled?: boolean;
}) {
  const { palette, shadows } = useHehTheme();
  return (
    <View style={styles.header}>
      {onBack ? (
        <GlassIconButton icon="back" label="Ana ekrana dön" testID="search-back" onPress={onBack} />
      ) : (
        <View style={styles.headerActionSpacer} />
      )}
      <View
        testID="heh-brand"
        accessible
        accessibilityLabel="HeH"
        pointerEvents="none"
        style={styles.brand}
      >
        <HehIcon name="bag" color={palette.textPrimary} size={26} />
      </View>
      <View
        testID="search-action-group"
        style={[
          onEditQuery && shadows.glass,
          {
            flexDirection: "row",
            borderRadius: 24,
            borderCurve: "continuous",
            backgroundColor: onEditQuery ? palette.glassSurface : "transparent",
          },
        ]}
      >
        {onEditQuery ? (
          <GlassIconButton
            icon="edit"
            label="Aramanı düzenle"
            testID="edit-search-query"
            onPress={onEditQuery}
            disabled={editingDisabled}
            grouped
          />
        ) : null}
        <GlassIconButton
          icon="more"
          label="Diğer seçenekler"
          testID="home-more-button"
          onPress={onMore}
          grouped={Boolean(onEditQuery)}
        />
      </View>
    </View>
  );
}

/** Reserve the same space for status/actions, so the central object stays anchored. */
export function SearchStage({
  visual,
  children,
}: {
  readonly visual: ReactNode;
  readonly children?: ReactNode;
}) {
  const { layout } = useHehTheme();
  const visualSize = Math.min(
    layout.isShortHeight ? SEARCH_METRICS.compactOrbitSize : SEARCH_METRICS.orbitSize,
    layout.width - 2 * layout.horizontalPadding,
  );
  const detailsHeight = layout.isShortHeight ? 184 : 208;
  return (
    <View
      testID="search-stage"
      style={{ flex: 1, width: "100%", minHeight: visualSize + detailsHeight }}
    >
      <View style={{ flexGrow: 1, alignItems: "center", justifyContent: "center" }}>{visual}</View>
      <View
        style={{
          minHeight: detailsHeight,
          alignItems: "center",
          gap: 8,
          paddingHorizontal: 12,
        }}
      >
        {children}
      </View>
    </View>
  );
}

export function MicrophoneOrbit({
  onPress,
  listening = false,
  disabled = false,
  testID = "home-voice-button",
  label = "Sesli ara",
  volumeLevel = null,
}: {
  readonly onPress?: () => void;
  readonly listening?: boolean;
  readonly disabled?: boolean;
  readonly testID?: string;
  readonly label?: string;
  readonly volumeLevel?: number | null;
}) {
  const { palette, layout, reducedMotion, motion } = useHehTheme();
  const orbitSize = Math.min(
    layout.isShortHeight ? SEARCH_METRICS.compactOrbitSize : SEARCH_METRICS.orbitSize,
    layout.width - 2 * layout.horizontalPadding,
  );
  const [activation] = useState(() => new Animated.Value(listening ? 1 : 0));
  useEffect(() => {
    if (reducedMotion) {
      activation.stopAnimation();
      activation.setValue(listening ? 1 : 0);
      return;
    }
    const animation = Animated.timing(activation, {
      toValue: listening ? 1 : 0,
      duration: motion.normalMs,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [activation, listening, reducedMotion, motion.normalMs]);
  return (
    <View
      style={{
        height: orbitSize,
        width: orbitSize,
        alignItems: "center",
        justifyContent: "center",
      }}
      testID="microphone-orbit"
    >
      <Animated.View
        style={{
          transform: [
            {
              scale: activation.interpolate({
                inputRange: [0, 1],
                outputRange: [SEARCH_METRICS.microphoneSize / 160, 1],
              }),
            },
          ],
        }}
      >
        <SpringPressable
          accessibilityRole="button"
          accessibilityLabel={label}
          accessibilityState={{ disabled }}
          disabled={disabled}
          testID={testID}
          onPress={onPress}
          pressScale={0.98}
          style={{
            width: 160,
            height: 160,
            minHeight: 48,
            borderRadius: 80,
            backgroundColor: palette.micSurface,
            alignItems: "center",
            justifyContent: "center",
            opacity: disabled ? 0.5 : 1,
          }}
        >
          <SearchOrb
            size={orbitSize}
            state={listening ? "listening" : "idle"}
            active={!disabled}
            volumeLevel={volumeLevel}
          />
        </SpringPressable>
      </Animated.View>
    </View>
  );
}

export function ModeSwitch({
  mode,
  onText,
  onVoice,
}: {
  readonly mode: "voice" | "text";
  readonly onText: () => void;
  readonly onVoice: () => void;
}) {
  const { palette, shadows, reducedMotion, motion } = useHehTheme();
  const [position] = useState(() => new Animated.Value(mode === "voice" ? 1 : 0));
  const segmentWidth = (SEARCH_METRICS.modeWidth - 8) / 2;
  useEffect(() => {
    if (reducedMotion) {
      position.stopAnimation();
      position.setValue(mode === "voice" ? 1 : 0);
      return;
    }
    const animation = Animated.timing(position, {
      toValue: mode === "voice" ? 1 : 0,
      duration: motion.normalMs,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [mode, position, reducedMotion, motion.normalMs]);
  return (
    <View
      testID="home-mode-switcher"
      style={{
        alignSelf: "center",
        flexDirection: "row",
        width: SEARCH_METRICS.modeWidth,
        height: SEARCH_METRICS.modeHeight,
        borderRadius: SEARCH_METRICS.modeHeight / 2,
        padding: 4,
        backgroundColor: palette.switchTrack,
      }}
    >
      <Animated.View
        testID="home-mode-selection"
        pointerEvents="none"
        style={[
          shadows.glass,
          {
            position: "absolute",
            top: 4,
            bottom: 4,
            left: 4,
            width: segmentWidth,
            borderRadius: (SEARCH_METRICS.modeHeight - 8) / 2,
            backgroundColor: palette.switchThumb,
            transform: [
              {
                translateX: position.interpolate({
                  inputRange: [0, 1],
                  outputRange: [0, segmentWidth],
                }),
              },
            ],
          },
        ]}
      />
      {(["text", "voice"] as const).map((option) => (
        <Pressable
          key={option}
          testID={option === "text" ? "home-text-button" : "home-mode-voice-button"}
          accessibilityRole="button"
          accessibilityLabel={option === "text" ? "Yazarak ara" : "Sesli moda geç"}
          accessibilityState={{ selected: mode === option }}
          onPress={option === "text" ? onText : onVoice}
          style={({ pressed }) => ({
            flex: 1,
            alignItems: "center",
            justifyContent: "center",
            minHeight: 48,
            marginVertical: -2,
            borderRadius: 24,
            opacity: pressed ? 0.6 : 1,
          })}
        >
          <HehIcon
            name={option === "text" ? "keyboard" : "wave"}
            size={22}
            color={mode === option ? palette.textPrimary : palette.textMuted}
          />
        </Pressable>
      ))}
    </View>
  );
}

export function PreparingSearch({ active = true }: { readonly active?: boolean }) {
  const { palette, typography, layout } = useHehTheme();
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setVisible(true), 120);
    return () => clearTimeout(timer);
  }, []);
  return (
    <View testID="search-preparing" accessibilityLiveRegion="polite" style={styles.preparing}>
      <SearchStage
        visual={
          <SearchOrb
            size={Math.min(
              layout.isShortHeight ? SEARCH_METRICS.compactOrbitSize : SEARCH_METRICS.orbitSize,
              layout.width - 2 * layout.horizontalPadding,
            )}
            state="thinking"
            active={active}
          />
        }
      >
        {visible ? (
          <>
            <Text
              style={{
                color: palette.textPrimary,
                fontSize: typography.heroTitle.fontSize,
                fontWeight: "600",
                marginTop: 0,
              }}
            >
              Hazırlanıyor...
            </Text>
            <Text
              style={{
                color: palette.textSecondary,
                fontSize: typography.caption.fontSize,
                marginTop: 8,
              }}
            >
              Kriterlerin ayıklanıyor.
            </Text>
          </>
        ) : null}
      </SearchStage>
    </View>
  );
}

const styles = StyleSheet.create({
  surface: { flex: 1, alignItems: "center" },
  frame: { flex: 1, width: "100%", maxWidth: 520, paddingBottom: 12 },
  header: {
    flexDirection: "row",
    minHeight: 56,
    alignItems: "center",
    justifyContent: "space-between",
  },
  headerActionSpacer: { width: 48, height: 48 },
  brand: {
    position: "absolute",
    left: "50%",
    marginLeft: -24,
    width: 48,
    height: 48,
    justifyContent: "center",
    alignItems: "center",
  },
  preparing: {
    flex: 1,
    minHeight: 384,
    alignItems: "center",
    justifyContent: "center",
    paddingBottom: SEARCH_METRICS.modeHeight,
  },
});
