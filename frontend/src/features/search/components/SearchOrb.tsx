import { useEffect, useId, useState } from "react";
import { Animated, AppState, Easing, Platform, View } from "react-native";
import Svg, { Circle, Defs, LinearGradient, Path, RadialGradient, Stop } from "react-native-svg";

import { HehIcon } from "@/components/HehIcon";
import { useHehTheme } from "@/theme";

type OrbState = "idle" | "listening" | "thinking";

/** Shared monochrome material; loops describe activity, never measured audio or progress. */
export function SearchOrb({
  size,
  state,
  active = true,
  volumeLevel = null,
}: {
  readonly size: number;
  readonly state: OrbState;
  readonly active?: boolean;
  readonly volumeLevel?: number | null;
}) {
  const { palette, isDark, reducedMotion } = useHehTheme();
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [phase] = useState(() => new Animated.Value(0));
  const [level] = useState(() => new Animated.Value(0));
  const [foreground, setForeground] = useState(
    AppState.currentState !== "background" && AppState.currentState !== "inactive",
  );
  const running = active && foreground && state !== "idle" && !reducedMotion;
  const measuredLevel =
    state === "listening" && volumeLevel !== null && Number.isFinite(volumeLevel)
      ? Math.max(0, Math.min(1, volumeLevel))
      : null;

  useEffect(() => {
    const subscription = AppState.addEventListener("change", (next) =>
      setForeground(next === "active"),
    );
    return () => subscription.remove();
  }, []);
  useEffect(() => {
    phase.setValue(0);
    if (!running) return;
    const animation = Animated.loop(
      Animated.timing(phase, {
        toValue: 1,
        duration: state === "thinking" ? 4200 : 5600,
        easing: Easing.linear,
        isInteraction: false,
        useNativeDriver: Platform.OS !== "web",
      }),
    );
    animation.start();
    return () => animation.stop();
  }, [running, state, phase]);
  useEffect(() => {
    if (reducedMotion || !active || !foreground) {
      level.stopAnimation();
      level.setValue(measuredLevel ?? 0);
      return;
    }
    const animation = Animated.timing(level, {
      toValue: measuredLevel ?? 0,
      duration: 100,
      isInteraction: false,
      useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [active, foreground, measuredLevel, reducedMotion, level]);

  return (
    <View
      pointerEvents="none"
      accessible={false}
      testID={`search-orb-${state}`}
      style={{
        width: size,
        height: size,
        alignItems: "center",
        justifyContent: "center",
        flexShrink: 0,
      }}
    >
      <Svg
        width={size}
        height={size}
        viewBox="0 0 288 288"
        style={{ position: "absolute" }}
        aria-hidden
      >
        <Defs>
          <RadialGradient id={`${id}shadow`} cx="50%" cy="55%" rx="50%" ry="50%">
            <Stop
              offset="0"
              stopColor={isDark ? "#FFFFFF" : "#000000"}
              stopOpacity={isDark ? 0.12 : 0.13}
            />
            <Stop
              offset="0.38"
              stopColor={isDark ? "#FFFFFF" : "#000000"}
              stopOpacity={isDark ? 0.08 : 0.08}
            />
            <Stop offset="0.65" stopColor={isDark ? "#FFFFFF" : "#000000"} stopOpacity={0.025} />
            <Stop offset="1" stopColor={isDark ? "#FFFFFF" : "#000000"} stopOpacity={0} />
          </RadialGradient>
        </Defs>
        <Circle cx={144} cy={144} r={144} fill={`url(#${id}shadow)`} />
      </Svg>
      <View
        style={{
          width: 160,
          height: 160,
          borderRadius: 80,
          backgroundColor: palette.micSurface,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {state === "idle" ? (
          <HehIcon name="mic" size={39} color={palette.micIcon} />
        ) : (
          <View style={{ width: 88, height: 88, alignItems: "center", justifyContent: "center" }}>
            {[0, 1, 2].map((index) => (
              <Animated.View
                key={index}
                testID={`orb-flow-${index}`}
                style={{
                  position: "absolute",
                  width: 88,
                  height: 88,
                  opacity: measuredLevel !== null ? 0.18 : 1,
                  transform: [
                    {
                      rotate: phase.interpolate({
                        inputRange: [0, 1],
                        outputRange: [
                          `${index * 120}deg`,
                          `${index * 120 + (index === 1 ? -360 : 360)}deg`,
                        ],
                      }),
                    },
                    {
                      scaleX: phase.interpolate({
                        inputRange: [0, 0.5, 1],
                        outputRange: [1, index === 1 ? 0.78 : 1.12, 1],
                      }),
                    },
                    {
                      scaleY: phase.interpolate({
                        inputRange: [0, 0.5, 1],
                        outputRange: [1, index === 1 ? 1.12 : 0.84, 1],
                      }),
                    },
                  ],
                }}
              >
                <Svg width={88} height={88} viewBox="0 0 88 88" aria-hidden>
                  <Defs>
                    <LinearGradient id={`${id}silk${index}`} x1="0" y1="0" x2="1" y2="1">
                      <Stop offset="0" stopColor={isDark ? "#F4F4F4" : "#252525"} />
                      <Stop offset="0.55" stopColor={isDark ? "#A7A7A7" : "#777777"} />
                      <Stop
                        offset="1"
                        stopColor={isDark ? "#555555" : "#DADADA"}
                        stopOpacity={0.45}
                      />
                    </LinearGradient>
                  </Defs>
                  <Path
                    d="M44 9C63 9 78 27 74 44C71 56 58 59 49 53C40 47 42 36 36 29C31 23 24 23 23 19C22 14 34 9 44 9Z"
                    fill={`url(#${id}silk${index})`}
                  />
                </Svg>
              </Animated.View>
            ))}
            {measuredLevel !== null ? (
              <View
                testID="voice-level-meter"
                style={{ flexDirection: "row", gap: 5, height: 56, alignItems: "center" }}
              >
                {[0.45, 0.75, 1, 0.75, 0.45].map((weight, index) => (
                  <Animated.View
                    key={index}
                    testID={`voice-level-bar-${index}`}
                    style={{
                      width: 4,
                      height: 48,
                      borderRadius: 2,
                      backgroundColor: palette.micIcon,
                      transform: [
                        {
                          scaleY: level.interpolate({
                            inputRange: [0, 1],
                            outputRange: [0.12, weight],
                          }),
                        },
                      ],
                    }}
                  />
                ))}
              </View>
            ) : null}
          </View>
        )}
      </View>
    </View>
  );
}
