import { Platform, type ViewStyle } from "react-native";

export interface ThemeShadowSet {
  readonly card: ViewStyle;
  readonly elevated: ViewStyle;
  readonly glass: ViewStyle;
  readonly pillAction: ViewStyle;
}

const LIGHT_SHADOWS: ThemeShadowSet = {
  card:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 10px 28px rgba(26, 34, 56, 0.08)" } as unknown as ViewStyle)
      : {
          shadowColor: "#1A2238",
          shadowOffset: { width: 0, height: 8 },
          shadowOpacity: 0.08,
          shadowRadius: 18,
          elevation: 4,
        },
  elevated:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 14px 34px rgba(26, 34, 56, 0.12)" } as unknown as ViewStyle)
      : {
          shadowColor: "#1A2238",
          shadowOffset: { width: 0, height: 12 },
          shadowOpacity: 0.12,
          shadowRadius: 24,
          elevation: 7,
        },
  glass:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 8px 20px rgba(26, 34, 56, 0.07)" } as unknown as ViewStyle)
      : {
          shadowColor: "#1A2238",
          shadowOffset: { width: 0, height: 6 },
          shadowOpacity: 0.07,
          shadowRadius: 14,
          elevation: 3,
        },
  pillAction:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 8px 20px rgba(26, 34, 56, 0.18)" } as unknown as ViewStyle)
      : {
          shadowColor: "#1A2238",
          shadowOffset: { width: 0, height: 6 },
          shadowOpacity: 0.18,
          shadowRadius: 14,
          elevation: 5,
        },
};

const DARK_SHADOWS: ThemeShadowSet = {
  card:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 12px 30px rgba(9, 13, 24, 0.42)" } as unknown as ViewStyle)
      : {
          shadowColor: "#090D18",
          shadowOffset: { width: 0, height: 8 },
          shadowOpacity: 0.42,
          shadowRadius: 18,
          elevation: 4,
        },
  elevated:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 16px 38px rgba(9, 13, 24, 0.56)" } as unknown as ViewStyle)
      : {
          shadowColor: "#090D18",
          shadowOffset: { width: 0, height: 12 },
          shadowOpacity: 0.56,
          shadowRadius: 24,
          elevation: 7,
        },
  glass:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 8px 20px rgba(9, 13, 24, 0.36)" } as unknown as ViewStyle)
      : {
          shadowColor: "#090D18",
          shadowOffset: { width: 0, height: 6 },
          shadowOpacity: 0.36,
          shadowRadius: 14,
          elevation: 3,
        },
  pillAction:
    Platform.OS === "web"
      ? ({ boxShadow: "0px 8px 22px rgba(9, 13, 24, 0.44)" } as unknown as ViewStyle)
      : {
          shadowColor: "#090D18",
          shadowOffset: { width: 0, height: 6 },
          shadowOpacity: 0.44,
          shadowRadius: 14,
          elevation: 5,
        },
};

/** Return soft Thunder Navy elevation shadows adapted to Light/Dark schemes. */
export function getThemeShadows(isDark: boolean): ThemeShadowSet {
  return isDark ? DARK_SHADOWS : LIGHT_SHADOWS;
}
