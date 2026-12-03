/** Monochrome design tokens & WCAG 2.1 helpers for heh. */

export type ThemeMode = "system" | "light" | "dark";
export type ResolvedThemeScheme = "light" | "dark";
export type CriterionVisualStatus = "applied" | "query_only" | "unsupported";

/** Core two-tone brand colors for heh. (Black & White). */
export const BRAND_PALETTE = {
  white: "#FFFFFF",
  black: "#000000",
} as const;

export interface ThemeColorPalette {
  readonly background: string;
  readonly surfaceElevated: string;
  readonly surfaceMuted: string;
  readonly surfacePressed: string;
  readonly textPrimary: string;
  readonly textSecondary: string;
  readonly textMuted: string;
  readonly textDisabled: string;
  readonly borderSubtle: string;
  readonly borderControl: string;
  readonly borderFocus: string;
  readonly accent: string;
  readonly accentPressed: string;
  readonly accentText: string;
  readonly ctaBackground: string;
  readonly ctaPressed: string;
  readonly ctaText: string;
  readonly ctaDisabledBackground: string;
  readonly ctaDisabledText: string;
  readonly iconPrimary: string;
  readonly iconSecondary: string;
  readonly iconOnInverse: string;
  readonly desktopCanvas: string;
  readonly switchTrack: string;
  readonly switchThumb: string;
  readonly switchActiveText: string;
  readonly switchInactiveText: string;
  readonly micSurface: string;
  readonly micIcon: string;
  readonly micActiveWave: string;
  readonly micBorder: string;
  readonly hairlineRim: string;
  readonly sheetBackdrop: string;
  readonly sheetSurface: string;
  readonly dividerSubtle: string;
  readonly shadowColor: string;
  readonly rowTintedOverlay: string;
  readonly glassSurface: string;
  readonly glassElevated: string;
  readonly glassPill: string;
  readonly glassRim: string;
  readonly ambientWarm: string;
  readonly ambientDeep: string;
}

export interface StatusBadgePalette {
  readonly label: string;
  readonly background: string;
  readonly text: string;
  readonly border: string;
  readonly borderStyle: "solid" | "dashed";
  readonly iconColor: string;
}

/** Light-mode palette: reference white canvas and black ink/actions. */
export const LIGHT_PALETTE: ThemeColorPalette = {
  background: "#FFFFFF",
  surfaceElevated: "#FFFFFF",
  surfaceMuted: "#F2F2F2",
  surfacePressed: "#E7E7E7",
  textPrimary: "#000000",
  textSecondary: "#444444",
  textMuted: "#666666",
  textDisabled: "#767676",
  borderSubtle: "#E6E6E6",
  borderControl: "#777777",
  borderFocus: "#000000",
  accent: "#000000",
  accentPressed: "#222222",
  accentText: "#FFFFFF",
  ctaBackground: "#000000",
  ctaPressed: "#222222",
  ctaText: "#FFFFFF",
  ctaDisabledBackground: "#ECECEC",
  ctaDisabledText: "#666666",
  iconPrimary: "#000000",
  iconSecondary: "#444444",
  iconOnInverse: "#FFFFFF",
  desktopCanvas: "#FFFFFF",
  switchTrack: "#F2F2F2",
  switchThumb: "#FFFFFF",
  switchActiveText: "#000000",
  switchInactiveText: "#666666",
  micSurface: "#FFFFFF",
  micIcon: "#000000",
  micActiveWave: "#000000",
  micBorder: "#ECECEC",
  hairlineRim: "#E6E6E6",
  sheetBackdrop: "rgba(0,0,0,0.58)",
  sheetSurface: "#FFFFFF",
  dividerSubtle: "#E6E6E6",
  shadowColor: "rgba(0,0,0,0.12)",
  rowTintedOverlay: "rgba(0,0,0,0.025)",
  glassSurface: "#F8F8F8",
  glassElevated: "#FFFFFF",
  glassPill: "#F2F2F2",
  glassRim: "#E8E8E8",
  ambientWarm: "#FFFFFF",
  ambientDeep: "#EEEEEE",
} as const;

export const DARK_PALETTE: ThemeColorPalette = {
  background: "#000000",
  surfaceElevated: "#121212",
  surfaceMuted: "#202020",
  surfacePressed: "#303030",
  textPrimary: "#FFFFFF",
  textSecondary: "#D0D0D0",
  textMuted: "#B0B0B0",
  textDisabled: "#999999",
  borderSubtle: "#333333",
  borderControl: "#999999",
  borderFocus: "#FFFFFF",
  accent: "#FFFFFF",
  accentPressed: "#DDDDDD",
  accentText: "#000000",
  ctaBackground: "#FFFFFF",
  ctaPressed: "#DDDDDD",
  ctaText: "#000000",
  ctaDisabledBackground: "#333333",
  ctaDisabledText: "#BBBBBB",
  iconPrimary: "#FFFFFF",
  iconSecondary: "#D0D0D0",
  iconOnInverse: "#000000",
  desktopCanvas: "#000000",
  switchTrack: "#181818",
  switchThumb: "#383838",
  switchActiveText: "#FFFFFF",
  switchInactiveText: "#AAAAAA",
  micSurface: "#242424",
  micIcon: "#FFFFFF",
  micActiveWave: "#FFFFFF",
  micBorder: "#292929",
  hairlineRim: "#333333",
  sheetBackdrop: "rgba(0,0,0,0.58)",
  sheetSurface: "#121212",
  dividerSubtle: "#333333",
  shadowColor: "rgba(0,0,0,0.5)",
  rowTintedOverlay: "rgba(255,255,255,0.03)",
  glassSurface: "#191919",
  glassElevated: "#242424",
  glassPill: "#242424",
  glassRim: "#333333",
  ambientWarm: "#222222",
  ambientDeep: "#000000",
} as const;

export const THEME_PALETTES: Readonly<Record<ResolvedThemeScheme, ThemeColorPalette>> = {
  light: LIGHT_PALETTE,
  dark: DARK_PALETTE,
} as const;

/**
 * Non-color-only criterion status styles.
 * Each status has distinct fill/border geometry alongside paired icon + Turkish text.
 */
export const STATUS_BADGE_TOKENS: Readonly<
  Record<ResolvedThemeScheme, Readonly<Record<CriterionVisualStatus, StatusBadgePalette>>>
> = {
  light: {
    applied: {
      label: "Filtre uygulandı",
      background: BRAND_PALETTE.black,
      text: BRAND_PALETTE.white,
      border: BRAND_PALETTE.black,
      borderStyle: "solid",
      iconColor: BRAND_PALETTE.white,
    },
    query_only: {
      label: "Arama metninde",
      background: LIGHT_PALETTE.surfaceMuted,
      text: LIGHT_PALETTE.textPrimary,
      border: LIGHT_PALETTE.borderControl,
      borderStyle: "solid",
      iconColor: LIGHT_PALETTE.iconPrimary,
    },
    unsupported: {
      label: "Uygulanamadı",
      background: LIGHT_PALETTE.background,
      text: LIGHT_PALETTE.textSecondary,
      border: LIGHT_PALETTE.borderControl,
      borderStyle: "dashed",
      iconColor: LIGHT_PALETTE.iconSecondary,
    },
  },
  dark: {
    applied: {
      label: "Filtre uygulandı",
      background: BRAND_PALETTE.white,
      text: BRAND_PALETTE.black,
      border: BRAND_PALETTE.white,
      borderStyle: "solid",
      iconColor: BRAND_PALETTE.black,
    },
    query_only: {
      label: "Arama metninde",
      background: DARK_PALETTE.surfaceMuted,
      text: DARK_PALETTE.textPrimary,
      border: DARK_PALETTE.borderControl,
      borderStyle: "solid",
      iconColor: DARK_PALETTE.iconPrimary,
    },
    unsupported: {
      label: "Uygulanamadı",
      background: DARK_PALETTE.background,
      text: DARK_PALETTE.textSecondary,
      border: DARK_PALETTE.borderControl,
      borderStyle: "dashed",
      iconColor: DARK_PALETTE.iconSecondary,
    },
  },
} as const;

/** Static light-mode constants kept for non-React contexts (e.g. widget config). */
export const COLORS = {
  black: LIGHT_PALETTE.textPrimary,
  white: LIGHT_PALETTE.background,
  surfaceMuted: LIGHT_PALETTE.surfaceMuted,
  textSecondary: LIGHT_PALETTE.textSecondary,
  borderSubtle: LIGHT_PALETTE.borderSubtle,
  borderControl: LIGHT_PALETTE.borderControl,
} as const;

const HEX_COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/;

function toLinearChannel(channel255: number): number {
  const normalized = channel255 / 255;
  return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4;
}

/** Compute WCAG 2.1 relative luminance for a `#RRGGBB` color string. */
export function hexToRelativeLuminance(hex: string): number {
  if (!HEX_COLOR_PATTERN.test(hex)) {
    throw new Error(`Expected #RRGGBB hex color, received '${hex}'`);
  }
  const r = Number.parseInt(hex.slice(1, 3), 16);
  const g = Number.parseInt(hex.slice(3, 5), 16);
  const b = Number.parseInt(hex.slice(5, 7), 16);

  return 0.2126 * toLinearChannel(r) + 0.7152 * toLinearChannel(g) + 0.0722 * toLinearChannel(b);
}

/** Compute WCAG 2.1 contrast ratio (`1..21`) between two `#RRGGBB` colors. */
export function getContrastRatio(foregroundHex: string, backgroundHex: string): number {
  const lumA = hexToRelativeLuminance(foregroundHex);
  const lumB = hexToRelativeLuminance(backgroundHex);
  const lighter = Math.max(lumA, lumB);
  const darker = Math.min(lumA, lumB);
  return (lighter + 0.05) / (darker + 0.05);
}

/** Check WCAG 2.1 AA text threshold (`>= 4.5` normal text, `>= 3.0` large text). */
export function meetsWcagAA(
  foregroundHex: string,
  backgroundHex: string,
  largeText = false,
): boolean {
  const threshold = largeText ? 3.0 : 4.5;
  return getContrastRatio(foregroundHex, backgroundHex) >= threshold;
}

/** Check WCAG 2.1 Non-Text Contrast threshold (`>= 3.0` for UI borders & controls). */
export function meetsWcagNonText(foregroundHex: string, backgroundHex: string): boolean {
  return getContrastRatio(foregroundHex, backgroundHex) >= 3.0;
}
