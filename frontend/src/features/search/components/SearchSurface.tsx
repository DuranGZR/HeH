import { useEffect, useRef, useState, type ComponentProps, type ReactNode } from "react";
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
import Svg, {
  Circle,
  Defs,
  LinearGradient,
  Path,
  RadialGradient,
  Rect,
  Stop,
} from "react-native-svg";

import { HehIcon, type HehIconName } from "@/components/HehIcon";
import { useHehTheme } from "@/theme";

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
  pressScale = 0.965,
  pressOpacity = 0.9,
  containerStyle,
  style,
  ...rest
}: Omit<ComponentProps<typeof Pressable>, "onPressIn" | "onPressOut"> & {
  readonly pressScale?: number;
  readonly pressOpacity?: number;
  readonly containerStyle?: StyleProp<ViewStyle>;
}) {
  const { reducedMotion } = useHehTheme();
  const [scale] = useState(() => new Animated.Value(1));
  const [opacity] = useState(() => new Animated.Value(1));

  const animateTo = (nextScale: number, nextOpacity: number): void => {
    if (reducedMotion || disabled) {
      scale.setValue(1);
      opacity.setValue(1);
      return;
    }
    Animated.parallel([
      Animated.spring(scale, {
        toValue: nextScale,
        damping: 24,
        stiffness: 340,
        mass: 0.75,
        useNativeDriver: Platform.OS !== "web",
      }),
      Animated.timing(opacity, {
        toValue: nextOpacity,
        duration: 90,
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
  size = 42,
  label,
  onPress,
  testID,
}: {
  readonly icon: HehIconName;
  readonly size?: number;
  readonly label: string;
  readonly onPress: () => void;
  readonly testID?: string;
}) {
  const { palette, shadows, isDark } = useHehTheme();
  const iconSize = icon === "more" ? 22 : 20;
  const radius = size / 2;

  return (
    <SpringPressable
      accessibilityRole="button"
      accessibilityLabel={label}
      hitSlop={6}
      onPress={onPress}
      pressScale={0.91}
      pressOpacity={0.86}
      testID={testID}
      style={[
        styles.glassIconBtn,
        shadows.glass,
        WEB_GLASS_BLUR,
        {
          width: size,
          height: size,
          borderRadius: radius,
          backgroundColor: palette.glassPill,
          borderWidth: 1,
          borderColor: palette.glassRim,
        },
      ]}
    >
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: radius }]}>
        <Svg width="100%" height="100%" viewBox="0 0 42 42" aria-hidden>
          <Defs>
            <LinearGradient
              id={`glass-btn-${icon}-${isDark ? "dark" : "light"}`}
              x1="0.14"
              y1="0.04"
              x2="0.86"
              y2="0.96"
            >
              <Stop
                offset="0"
                stopColor={isDark ? "#ECDFC6" : "#FFFDF8"}
                stopOpacity={isDark ? "0.14" : "0.42"}
              />
              <Stop offset="0.52" stopColor={palette.background} stopOpacity="0.02" />
              <Stop offset="1" stopColor="#1A2238" stopOpacity={isDark ? "0.18" : "0.05"} />
            </LinearGradient>
          </Defs>
          <Rect
            width="42"
            height="42"
            rx="21"
            fill={`url(#glass-btn-${icon}-${isDark ? "dark" : "light"})`}
          />
        </Svg>
      </View>
      <HehIcon
        name={icon}
        color={palette.textPrimary}
        size={iconSize}
        strokeWidth={icon === "more" ? 1.5 : 1.75}
      />
    </SpringPressable>
  );
}

export function EditorialHeadline({
  leading,
  accent,
  subtitle,
  align = "left",
  style,
}: {
  readonly leading?: string;
  readonly accent: string;
  readonly subtitle?: string;
  readonly align?: "left" | "center";
  readonly style?: StyleProp<ViewStyle>;
}) {
  const { palette, typography } = useHehTheme();
  return (
    <View style={[{ gap: 6, alignItems: align === "center" ? "center" : "flex-start" }, style]}>
      <Text
        accessibilityRole="header"
        maxFontSizeMultiplier={typography.editorialAccent.maxFontSizeMultiplier}
        style={[
          typography.editorialHero,
          {
            color: palette.textSecondary,
            textAlign: align,
          },
        ]}
      >
        {leading ? `${leading} ` : ""}
        <Text style={[typography.editorialAccent, { color: palette.textPrimary }]}>{accent}</Text>
      </Text>
      {subtitle ? (
        <Text
          maxFontSizeMultiplier={typography.caption.maxFontSizeMultiplier}
          style={[
            typography.caption,
            {
              color: palette.textSecondary,
              textAlign: align,
              lineHeight: 19,
            },
          ]}
        >
          {subtitle}
        </Text>
      ) : null}
    </View>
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
  const { reducedMotion } = useHehTheme();
  const [entry] = useState(() => new Animated.Value(reducedMotion ? 1 : 0));

  useEffect(() => {
    if (reducedMotion) {
      entry.setValue(1);
      return undefined;
    }
    const duration = direction === "up" ? 420 : 280;
    const animation = Animated.timing(entry, {
      toValue: 1,
      duration,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [delay, direction, entry, reducedMotion]);

  const offset = direction === "up" ? 16 : direction === "left" ? 16 : -16;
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
  const { reducedMotion } = useHehTheme();
  const [mounted, setMounted] = useState(expanded);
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
        duration: 240,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      });
      anim.start();
      return () => anim.stop();
    }
    progress.stopAnimation();
    const anim = Animated.timing(progress, {
      toValue: 0,
      duration: 180,
      easing: Easing.in(Easing.cubic),
      useNativeDriver: false,
    });
    anim.start(({ finished }) => {
      if (finished) {
        setMounted(false);
      }
    });
    return () => anim.stop();
  }, [expanded, progress, reducedMotion]);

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
          outputRange: [0, maxHeight],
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
      {children}
    </Animated.View>
  );
}

export function SearchSurface({
  children,
  testID,
  exiting = false,
  onExitComplete,
}: {
  readonly children: ReactNode;
  readonly testID?: string;
  readonly exiting?: boolean;
  readonly onExitComplete?: () => void;
}) {
  const { palette, isDark, layout, reducedMotion } = useHehTheme();
  const desktop = Platform.OS === "web" && layout.width > 600;
  const desktopPaddingY = layout.height > 760 ? 20 : 10;
  const [exitProgress] = useState(() => new Animated.Value(0));
  const [glowBreath] = useState(() => new Animated.Value(0));
  const onExitCompleteRef = useRef(onExitComplete);

  useEffect(() => {
    onExitCompleteRef.current = onExitComplete;
  }, [onExitComplete]);

  useEffect(() => {
    if (reducedMotion) {
      glowBreath.setValue(0);
      return undefined;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(glowBreath, {
          toValue: 1,
          duration: 4200,
          easing: Easing.inOut(Easing.cubic),
          useNativeDriver: Platform.OS !== "web",
        }),
        Animated.timing(glowBreath, {
          toValue: 0,
          duration: 4200,
          easing: Easing.inOut(Easing.cubic),
          useNativeDriver: Platform.OS !== "web",
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [glowBreath, reducedMotion]);

  useEffect(() => {
    if (!exiting) {
      exitProgress.setValue(0);
      return undefined;
    }
    if (reducedMotion) {
      onExitCompleteRef.current?.();
      return undefined;
    }
    const anim = Animated.timing(exitProgress, {
      toValue: 1,
      duration: 210,
      easing: Easing.inOut(Easing.cubic),
      useNativeDriver: Platform.OS !== "web",
    });
    anim.start(({ finished }) => {
      if (finished) {
        onExitCompleteRef.current?.();
      }
    });
    return () => anim.stop();
  }, [exiting, exitProgress, reducedMotion]);

  return (
    <SafeAreaView
      edges={["top", "right", "bottom", "left"]}
      testID={testID}
      style={[
        styles.surface,
        {
          backgroundColor: desktop ? palette.desktopCanvas : palette.background,
          paddingVertical: desktop ? desktopPaddingY : 0,
        },
      ]}
    >
      <Animated.View
        style={{
          flex: 1,
          width: "100%",
          alignItems: "center",
          opacity: exitProgress.interpolate({ inputRange: [0, 1], outputRange: [1, 0] }),
          transform: reducedMotion
            ? []
            : [
                {
                  translateX: exitProgress.interpolate({
                    inputRange: [0, 1],
                    outputRange: [0, 32],
                  }),
                },
              ],
        }}
      >
        <Reveal
          testID="home-frame"
          style={[
            styles.frame,
            {
              backgroundColor: palette.background,
              paddingHorizontal: layout.horizontalPadding,
              paddingTop: layout.isShortHeight ? 18 : Platform.OS === "web" ? 36 : 22,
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
        >
          <View
            pointerEvents="none"
            testID="surface-ambient-background"
            style={[StyleSheet.absoluteFill, { overflow: "hidden" }]}
          >
            <Svg
              width="100%"
              height="100%"
              preserveAspectRatio="none"
              viewBox="0 0 390 844"
              aria-hidden
            >
              <Defs>
                <LinearGradient id="heh-ambient-wash" x1="0.05" y1="0" x2="0.92" y2="0.95">
                  <Stop
                    offset="0"
                    stopColor={palette.ambientWarm}
                    stopOpacity={isDark ? "0.72" : "0.78"}
                  />
                  <Stop offset="0.55" stopColor={palette.background} stopOpacity="0" />
                  <Stop
                    offset="1"
                    stopColor={palette.ambientDeep}
                    stopOpacity={isDark ? "0.52" : "0.34"}
                  />
                </LinearGradient>
                <RadialGradient id="heh-ambient-bottom" cx="14%" cy="92%" r="55%">
                  <Stop
                    offset="0"
                    stopColor={palette.ambientDeep}
                    stopOpacity={isDark ? "0.35" : "0.28"}
                  />
                  <Stop offset="1" stopColor={palette.background} stopOpacity="0" />
                </RadialGradient>
              </Defs>
              <Rect width="390" height="844" fill="url(#heh-ambient-wash)" />
              <Rect width="390" height="844" fill="url(#heh-ambient-bottom)" />
            </Svg>
            <Animated.View
              style={[
                StyleSheet.absoluteFill,
                {
                  opacity: reducedMotion
                    ? 0.85
                    : glowBreath.interpolate({ inputRange: [0, 1], outputRange: [0.78, 1] }),
                  transform: reducedMotion
                    ? []
                    : [
                        {
                          scale: glowBreath.interpolate({
                            inputRange: [0, 1],
                            outputRange: [1, 1.055],
                          }),
                        },
                        {
                          translateY: glowBreath.interpolate({
                            inputRange: [0, 1],
                            outputRange: [0, -8],
                          }),
                        },
                      ],
                },
              ]}
            >
              <Svg
                width="100%"
                height="100%"
                preserveAspectRatio="none"
                viewBox="0 0 390 844"
                aria-hidden
              >
                <Defs>
                  <RadialGradient id="heh-ambient-top" cx="84%" cy="10%" r="62%">
                    <Stop
                      offset="0"
                      stopColor={palette.ambientWarm}
                      stopOpacity={isDark ? "0.62" : "0.86"}
                    />
                    <Stop
                      offset="0.55"
                      stopColor={palette.ambientWarm}
                      stopOpacity={isDark ? "0.22" : "0.32"}
                    />
                    <Stop offset="1" stopColor={palette.background} stopOpacity="0" />
                  </RadialGradient>
                </Defs>
                <Rect width="390" height="844" fill="url(#heh-ambient-top)" />
              </Svg>
            </Animated.View>
          </View>
          {children}
        </Reveal>
      </Animated.View>
    </SafeAreaView>
  );
}

export function SearchHeader({
  onMore,
  onBack,
}: {
  readonly onMore: () => void;
  readonly onBack?: () => void;
}) {
  const { palette } = useHehTheme();
  return (
    <View style={styles.header}>
      {onBack ? (
        <GlassIconButton icon="back" label="Ana ekrana dön" onPress={onBack} testID="search-back" />
      ) : (
        <View style={styles.headerActionSpacer} />
      )}
      <View
        accessible
        accessibilityLabel="heh."
        pointerEvents="none"
        testID="heh-brand"
        style={styles.brand}
      >
        <HehIcon name="bag" color={palette.textPrimary} size={34} strokeWidth={1.65} />
      </View>
      <GlassIconButton
        icon="more"
        label="Diğer seçenekler"
        onPress={onMore}
        testID="home-more-button"
      />
    </View>
  );
}

const WAVE_BARS: ReadonlyArray<{
  readonly height: number;
  readonly channel: 0 | 1 | 2;
  readonly minScale: number;
  readonly maxScale: number;
}> = [
  { height: 18, channel: 0, minScale: 0.4, maxScale: 0.9 },
  { height: 30, channel: 1, minScale: 0.35, maxScale: 1.0 },
  { height: 46, channel: 2, minScale: 0.45, maxScale: 1.0 },
  { height: 58, channel: 0, minScale: 0.38, maxScale: 1.0 },
  { height: 68, channel: 1, minScale: 0.5, maxScale: 1.0 },
  { height: 56, channel: 2, minScale: 0.35, maxScale: 0.96 },
  { height: 42, channel: 0, minScale: 0.42, maxScale: 1.0 },
  { height: 28, channel: 1, minScale: 0.36, maxScale: 0.95 },
  { height: 16, channel: 2, minScale: 0.45, maxScale: 0.88 },
];

function createWaveLoop(
  value: Animated.Value,
  durationMs: number,
  initialDelayMs = 0,
): Animated.CompositeAnimation {
  return Animated.loop(
    Animated.sequence([
      Animated.timing(value, {
        toValue: 1,
        duration: durationMs,
        delay: initialDelayMs,
        easing: Easing.inOut(Easing.sin),
        useNativeDriver: Platform.OS !== "web",
      }),
      Animated.timing(value, {
        toValue: 0,
        duration: Math.round(durationMs * 1.15),
        easing: Easing.inOut(Easing.sin),
        useNativeDriver: Platform.OS !== "web",
      }),
    ]),
  );
}

function LiveWaveform() {
  const { palette, reducedMotion } = useHehTheme();
  const [oscA] = useState(() => new Animated.Value(0));
  const [oscB] = useState(() => new Animated.Value(0.35));
  const [oscC] = useState(() => new Animated.Value(0.7));
  const [entryScale] = useState(() => new Animated.Value(reducedMotion ? 1 : 0.72));

  useEffect(() => {
    if (reducedMotion) {
      entryScale.setValue(1);
      return undefined;
    }
    const enterAnim = Animated.spring(entryScale, {
      toValue: 1,
      damping: 18,
      stiffness: 220,
      useNativeDriver: Platform.OS !== "web",
    });
    const loopA = createWaveLoop(oscA, 460);
    const loopB = createWaveLoop(oscB, 610);
    const loopC = createWaveLoop(oscC, 760);

    enterAnim.start();
    loopA.start();
    loopB.start();
    loopC.start();

    return () => {
      enterAnim.stop();
      loopA.stop();
      loopB.stop();
      loopC.stop();
    };
  }, [entryScale, oscA, oscB, oscC, reducedMotion]);

  const channels = [oscA, oscB, oscC] as const;

  return (
    <Animated.View
      style={{
        flexDirection: "row",
        alignItems: "center",
        gap: 5,
        height: 74,
        transform: [{ scale: entryScale }],
      }}
    >
      {WAVE_BARS.map((bar, idx) => {
        const driver = channels[bar.channel];
        const invert = idx % 2 === 1;
        return (
          <Animated.View
            key={idx}
            style={{
              width: 3.5,
              height: bar.height,
              borderRadius: 4,
              backgroundColor: palette.micActiveWave,
              opacity: reducedMotion
                ? 0.9
                : driver.interpolate({
                    inputRange: [0, 1],
                    outputRange: invert ? [0.95, 0.55] : [0.55, 0.98],
                  }),
              transform: reducedMotion
                ? []
                : [
                    {
                      scaleY: driver.interpolate({
                        inputRange: [0, 1],
                        outputRange: invert
                          ? [bar.maxScale, bar.minScale]
                          : [bar.minScale, bar.maxScale],
                      }),
                    },
                  ],
            }}
          />
        );
      })}
    </Animated.View>
  );
}

export function MicrophoneOrbit({
  onPress,
  listening = false,
  disabled = false,
  testID = "home-voice-button",
  label = "Sesli ara",
}: {
  readonly onPress?: () => void;
  readonly listening?: boolean;
  readonly disabled?: boolean;
  readonly testID?: string;
  readonly label?: string;
}) {
  const { palette, isDark, reducedMotion, layout } = useHehTheme();
  const [breath] = useState(() => new Animated.Value(0));
  const [rippleA] = useState(() => new Animated.Value(0));
  const [rippleB] = useState(() => new Animated.Value(0));
  const [press] = useState(() => new Animated.Value(1));
  const diameter = Math.min(352, layout.width - 16);

  useEffect(() => {
    if (reducedMotion || disabled) {
      breath.setValue(0);
      rippleA.setValue(0);
      rippleB.setValue(0);
      return undefined;
    }

    const breathAnim = Animated.loop(
      Animated.sequence([
        Animated.timing(breath, {
          toValue: 1,
          duration: listening ? 900 : 2800,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: Platform.OS !== "web",
        }),
        Animated.timing(breath, {
          toValue: 0,
          duration: listening ? 900 : 2800,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: Platform.OS !== "web",
        }),
      ]),
    );
    breathAnim.start();

    if (!listening) {
      rippleA.setValue(0);
      rippleB.setValue(0);
      return () => breathAnim.stop();
    }

    const createRipple = (val: Animated.Value, delayMs: number) =>
      Animated.loop(
        Animated.sequence([
          Animated.delay(delayMs),
          Animated.timing(val, {
            toValue: 1,
            duration: 1800,
            easing: Easing.out(Easing.quad),
            useNativeDriver: Platform.OS !== "web",
          }),
          Animated.timing(val, {
            toValue: 0,
            duration: 0,
            useNativeDriver: Platform.OS !== "web",
          }),
        ]),
      );

    const loopRippleA = createRipple(rippleA, 0);
    const loopRippleB = createRipple(rippleB, 900);
    loopRippleA.start();
    loopRippleB.start();

    return () => {
      breathAnim.stop();
      loopRippleA.stop();
      loopRippleB.stop();
    };
  }, [breath, disabled, listening, reducedMotion, rippleA, rippleB]);

  const animatePress = (toValue: number) => {
    if (!reducedMotion && !disabled) {
      Animated.spring(press, {
        toValue,
        damping: 18,
        stiffness: 260,
        useNativeDriver: Platform.OS !== "web",
      }).start();
    }
  };

  const renderRippleRing = (driver: Animated.Value, key: string) =>
    listening && !reducedMotion && !disabled ? (
      <Animated.View
        key={key}
        pointerEvents="none"
        style={{
          position: "absolute",
          width: 154,
          height: 154,
          opacity: driver.interpolate({
            inputRange: [0, 0.25, 1],
            outputRange: [0, 0.75, 0],
          }),
          transform: [
            {
              scale: driver.interpolate({
                inputRange: [0, 1],
                outputRange: [1, 2.25],
              }),
            },
          ],
        }}
      >
        <Svg width={154} height={154} viewBox="0 0 154 154" aria-hidden>
          <Defs>
            <RadialGradient id={`heh-pulse-${key}-${isDark ? "dark" : "light"}`}>
              <Stop
                offset="0.48"
                stopColor={isDark ? palette.textPrimary : palette.micSurface}
                stopOpacity={isDark ? "0.26" : "0.24"}
              />
              <Stop
                offset="0.76"
                stopColor={isDark ? palette.textPrimary : palette.micSurface}
                stopOpacity={isDark ? "0.1" : "0.09"}
              />
              <Stop offset="1" stopColor={palette.background} stopOpacity="0" />
            </RadialGradient>
          </Defs>
          <Circle
            cx="77"
            cy="77"
            r="76"
            fill={`url(#heh-pulse-${key}-${isDark ? "dark" : "light"})`}
          />
        </Svg>
      </Animated.View>
    ) : null;

  const haloGradientId = isDark ? "heh-halo-dark" : "heh-halo-light";

  return (
    <View style={[styles.orbit, { width: diameter, height: diameter }]} testID="microphone-orbit">
      <Animated.View
        pointerEvents="none"
        style={{
          position: "absolute",
          opacity: disabled
            ? 0.25
            : breath.interpolate({ inputRange: [0, 1], outputRange: [0.76, 1] }),
          transform: disabled
            ? []
            : [
                {
                  scale: breath.interpolate({
                    inputRange: [0, 1],
                    outputRange: [0.975, 1.035],
                  }),
                },
              ],
        }}
      >
        <Svg width={diameter} height={diameter} viewBox="0 0 366 366" aria-hidden>
          <Defs>
            {isDark ? (
              <RadialGradient id={haloGradientId}>
                <Stop offset="0" stopColor={palette.textPrimary} stopOpacity="0.22" />
                <Stop offset="0.42" stopColor={palette.textPrimary} stopOpacity="0.16" />
                <Stop offset="0.56" stopColor={palette.textPrimary} stopOpacity="0.09" />
                <Stop offset="0.72" stopColor={palette.textPrimary} stopOpacity="0.04" />
                <Stop offset="0.86" stopColor={palette.textPrimary} stopOpacity="0.012" />
                <Stop offset="1" stopColor={palette.background} stopOpacity="0" />
              </RadialGradient>
            ) : (
              <RadialGradient id={haloGradientId}>
                <Stop offset="0" stopColor={palette.micSurface} stopOpacity="0.24" />
                <Stop offset="0.42" stopColor={palette.micSurface} stopOpacity="0.18" />
                <Stop offset="0.56" stopColor={palette.micSurface} stopOpacity="0.1" />
                <Stop offset="0.7" stopColor={palette.micSurface} stopOpacity="0.045" />
                <Stop offset="0.84" stopColor={palette.micSurface} stopOpacity="0.014" />
                <Stop offset="1" stopColor={palette.background} stopOpacity="0" />
              </RadialGradient>
            )}
          </Defs>
          <Circle cx="183" cy="183" r="182" fill={`url(#${haloGradientId})`} />
        </Svg>
      </Animated.View>

      {renderRippleRing(rippleA, "ripple-a")}
      {renderRippleRing(rippleB, "ripple-b")}

      <Animated.View style={{ transform: [{ scale: press }], opacity: disabled ? 0.45 : 1 }}>
        <View
          pointerEvents="none"
          style={[
            styles.micGlassRing,
            {
              backgroundColor: isDark ? "rgba(236, 223, 198, 0.05)" : "rgba(245, 236, 218, 0.36)",
              borderColor: palette.glassRim,
            },
          ]}
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={label}
          accessibilityHint="Mikrofon yalnızca açık iznin ve dokunuşunla başlatılır."
          accessibilityState={{ disabled }}
          disabled={disabled}
          onPress={onPress}
          onPressIn={() => animatePress(0.94)}
          onPressOut={() => animatePress(1)}
          testID={testID}
          style={[
            styles.microphone,
            {
              backgroundColor: palette.micSurface,
              borderWidth: 1,
              borderColor: palette.micBorder,
              boxShadow: isDark
                ? `0 16px 38px ${palette.shadowColor}, inset 0 1px 1px rgba(236, 223, 198, 0.14)`
                : "0 14px 32px rgba(26, 34, 56, 0.24), 0 4px 12px rgba(26, 34, 56, 0.12), inset 0 1px 1px rgba(255, 252, 245, 0.2)",
            },
          ]}
        >
          {listening ? (
            <LiveWaveform />
          ) : (
            <HehIcon name="mic" size={46} color={palette.micIcon} strokeWidth={1.45} />
          )}
        </Pressable>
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
  const { palette, shadows, reducedMotion } = useHehTheme();
  const [selection] = useState(() => new Animated.Value(mode === "voice" ? 1 : 0));

  useEffect(() => {
    if (reducedMotion) {
      selection.setValue(mode === "voice" ? 1 : 0);
      return undefined;
    }
    const animation = Animated.spring(selection, {
      toValue: mode === "voice" ? 1 : 0,
      damping: 30,
      stiffness: 300,
      mass: 0.85,
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [mode, reducedMotion, selection]);

  const textOpacity = selection.interpolate({ inputRange: [0, 1], outputRange: [1, 0.78] });
  const textScale = selection.interpolate({ inputRange: [0, 1], outputRange: [1.04, 0.94] });
  const voiceOpacity = selection.interpolate({ inputRange: [0, 1], outputRange: [0.78, 1] });
  const voiceScale = selection.interpolate({ inputRange: [0, 1], outputRange: [0.94, 1.04] });

  return (
    <View
      style={[
        styles.modeSwitch,
        shadows.glass,
        WEB_GLASS_BLUR,
        {
          backgroundColor: palette.switchTrack,
          borderWidth: 1,
          borderColor: palette.hairlineRim,
        },
      ]}
      testID="home-mode-switcher"
    >
      <Animated.View
        pointerEvents="none"
        style={[
          shadows.glass,
          {
            position: "absolute",
            left: 3,
            top: 3,
            bottom: 3,
            width: 114,
            borderRadius: 26,
            backgroundColor: palette.switchThumb,
            transform: [
              { translateX: selection.interpolate({ inputRange: [0, 1], outputRange: [0, 114] }) },
            ],
          },
        ]}
      />
      <Pressable
        hitSlop={4}
        testID="home-text-button"
        accessibilityRole="button"
        accessibilityLabel="Yazarak ara"
        accessibilityState={{ selected: mode === "text" }}
        onPress={onText}
        style={styles.modeOption}
      >
        <Animated.View style={{ opacity: textOpacity, transform: [{ scale: textScale }] }}>
          <HehIcon
            name="keyboard"
            size={24}
            color={mode === "text" ? palette.switchActiveText : palette.switchInactiveText}
            strokeWidth={1.55}
          />
        </Animated.View>
      </Pressable>
      <Pressable
        hitSlop={4}
        testID="home-mode-voice-button"
        accessibilityRole="button"
        accessibilityLabel="Sesli moda geç"
        accessibilityState={{ selected: mode === "voice" }}
        onPress={onVoice}
        style={styles.modeOption}
      >
        <Animated.View style={{ opacity: voiceOpacity, transform: [{ scale: voiceScale }] }}>
          <HehIcon
            name="wave"
            size={24}
            color={mode === "voice" ? palette.switchActiveText : palette.switchInactiveText}
            strokeWidth={1.55}
          />
        </Animated.View>
      </Pressable>
    </View>
  );
}

export function PreparingSearch() {
  const { palette, isDark, reducedMotion } = useHehTheme();
  const [phase] = useState(() => new Animated.Value(0));
  const [orbit] = useState(() => new Animated.Value(0));

  useEffect(() => {
    if (reducedMotion) return undefined;
    const breathLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(phase, {
          toValue: 1,
          duration: 1350,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: Platform.OS !== "web",
        }),
        Animated.timing(phase, {
          toValue: 0,
          duration: 1350,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: Platform.OS !== "web",
        }),
      ]),
    );
    const orbitLoop = Animated.loop(
      Animated.timing(orbit, {
        toValue: 1,
        duration: 2400,
        easing: Easing.linear,
        useNativeDriver: Platform.OS !== "web",
      }),
    );
    breathLoop.start();
    orbitLoop.start();
    return () => {
      breathLoop.stop();
      orbitLoop.stop();
    };
  }, [orbit, phase, reducedMotion]);

  return (
    <View style={styles.preparing} accessibilityLiveRegion="polite" testID="search-preparing">
      <View style={styles.preparingOrbStage}>
        <Animated.View
          pointerEvents="none"
          style={{
            position: "absolute",
            transform: [
              {
                rotate: orbit.interpolate({
                  inputRange: [0, 1],
                  outputRange: ["0deg", "360deg"],
                }),
              },
            ],
          }}
        >
          <Svg width={176} height={176} viewBox="0 0 176 176" aria-hidden>
            <Circle
              cx="88"
              cy="88"
              r="82"
              fill="none"
              stroke={palette.borderSubtle}
              strokeWidth="1"
            />
            <Circle
              cx="88"
              cy="88"
              r="82"
              fill="none"
              stroke={palette.accent}
              strokeOpacity={0.9}
              strokeWidth="1.75"
              strokeDasharray="72 444"
              strokeLinecap="round"
            />
          </Svg>
        </Animated.View>

        <Animated.View
          pointerEvents="none"
          style={{
            position: "absolute",
            opacity: 0.45,
            transform: [
              {
                rotate: phase.interpolate({
                  inputRange: [0, 1],
                  outputRange: ["16deg", "-14deg"],
                }),
              },
              {
                scale: phase.interpolate({
                  inputRange: [0, 1],
                  outputRange: [1.04, 0.94],
                }),
              },
            ],
          }}
        >
          <Svg width={132} height={132} viewBox="0 0 100 100" aria-hidden>
            <Path
              d="M52 10C68 12 85 21 89 39C94 59 80 82 61 88C43 94 21 83 13 65C4 46 14 24 31 15C38 11 45 9 52 10Z"
              fill={isDark ? palette.surfaceMuted : palette.borderSubtle}
            />
          </Svg>
        </Animated.View>

        <Animated.View
          style={{
            transform: [
              {
                rotate: phase.interpolate({
                  inputRange: [0, 1],
                  outputRange: ["-10deg", "14deg"],
                }),
              },
              {
                scale: phase.interpolate({
                  inputRange: [0, 1],
                  outputRange: [0.95, 1.05],
                }),
              },
            ],
          }}
        >
          <Svg width={120} height={120} viewBox="0 0 100 100" aria-hidden>
            <Defs>
              <RadialGradient id="heh-analysis" cx="35%" cy="30%" r="80%">
                <Stop offset="0" stopColor={isDark ? "#F5ECDA" : "#4A5678"} />
                <Stop offset="0.55" stopColor={isDark ? "#9E9482" : "#28324F"} />
                <Stop offset="1" stopColor={isDark ? "#354166" : "#1A2238"} />
              </RadialGradient>
            </Defs>
            <Path
              d="M49 9C63 4 67 19 80 24C97 31 96 45 86 57C77 68 78 84 62 89C46 95 38 81 25 76C10 70 5 57 13 43C21 30 30 14 49 9Z"
              fill="url(#heh-analysis)"
            />
          </Svg>
        </Animated.View>
      </View>

      <Text style={[styles.preparingTitle, { color: palette.textPrimary }]}>Hazırlanıyor...</Text>
      <Text style={[styles.preparingCaption, { color: palette.textSecondary }]}>
        Kriterlerin ayıklanıyor.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  surface: { flex: 1, alignItems: "center" },
  frame: { flex: 1, width: "100%", maxWidth: 430, paddingBottom: 28 },
  header: {
    flexDirection: "row",
    height: 52,
    alignItems: "center",
    justifyContent: "space-between",
  },
  headerActionSpacer: {
    width: 42,
    height: 42,
  },
  glassIconBtn: {
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  brand: {
    position: "absolute",
    left: "50%",
    marginLeft: -24,
    width: 48,
    height: 48,
    justifyContent: "center",
    alignItems: "center",
  },
  orbit: { width: 284, height: 284, alignItems: "center", justifyContent: "center" },
  micGlassRing: {
    position: "absolute",
    top: -10,
    left: -10,
    width: 174,
    height: 174,
    borderRadius: 87,
    borderWidth: 1,
  },
  microphone: {
    width: 154,
    height: 154,
    minHeight: 48,
    borderRadius: 100,
    alignItems: "center",
    justifyContent: "center",
  },
  modeSwitch: {
    alignSelf: "center",
    flexDirection: "row",
    width: 236,
    height: 60,
    borderRadius: 30,
    padding: 4,
  },
  modeOption: { flex: 1, alignItems: "center", justifyContent: "center", borderRadius: 26 },
  preparing: { flex: 1, alignItems: "center", justifyContent: "center", paddingBottom: 52 },
  preparingOrbStage: {
    width: 176,
    height: 176,
    alignItems: "center",
    justifyContent: "center",
  },
  preparingTitle: { fontSize: 20, fontWeight: "600", marginTop: 28, letterSpacing: -0.5 },
  preparingCaption: { fontSize: 13, marginTop: 8 },
});
