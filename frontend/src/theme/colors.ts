/** Tahini Cream & Thunder Navy dual-tone design tokens & WCAG 2.1 helpers for heh. */

export type ThemeMode = "system" | "light" | "dark";
export type ResolvedThemeScheme = "light" | "dark";
export type CriterionVisualStatus = "applied" | "query_only" | "unsupported";

/** Core two-tone brand colors for heh. (Tahini Cream & Thunder Navy). */
export const BRAND_PALETTE = {
  tahiniCream: "#ECDFC6",
  thunderNavy: "#1A2238",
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

/** Light-mode palette: Tahini Cream (#ECDFC6) canvas & Thunder Navy (#1A2238) ink/actions. */
export const LIGHT_PALETTE: ThemeColorPalette = {
  background: BRAND_PALETTE.tahiniCream,
  surfaceElevated: "#F5ECDA",
  surfaceMuted: "#E2D2B4",
  surfacePressed: "#D7C4A1",
  textPrimary: BRAND_PALETTE.thunderNavy,
  textSecondary: "#364059",
  textMuted: "#475068",
  textDisabled: "#575F75",
  borderSubtle: "#C7B596",
  borderControl: "#575F75",
  borderFocus: BRAND_PALETTE.thunderNavy,
  accent: BRAND_PALETTE.thunderNavy,
  accentPressed: "#273252",
  accentText: BRAND_PALETTE.tahiniCream,
  ctaBackground: BRAND_PALETTE.thunderNavy,
  ctaPressed: "#273252",
  ctaText: BRAND_PALETTE.tahiniCream,
  ctaDisabledBackground: "#DAC9AA",
  ctaDisabledText: "#475068",
  iconPrimary: BRAND_PALETTE.thunderNavy,
  iconSecondary: "#364059",
  iconOnInverse: BRAND_PALETTE.tahiniCream,
  desktopCanvas: "#E1D2B6",
  switchTrack: "#E2D2B4",
  switchThumb: BRAND_PALETTE.thunderNavy,
  switchActiveText: BRAND_PALETTE.tahiniCream,
  switchInactiveText: "#364059",
  micSurface: BRAND_PALETTE.thunderNavy,
  micIcon: BRAND_PALETTE.tahiniCream,
  micActiveWave: BRAND_PALETTE.tahiniCream,
  micBorder: "rgba(236, 223, 198, 0.22)",
  hairlineRim: "rgba(26, 34, 56, 0.14)",
  sheetBackdrop: "rgba(26, 34, 56, 0.44)",
  sheetSurface: "#F5ECDA",
  dividerSubtle: "#D5C4A6",
  shadowColor: "rgba(26, 34, 56, 0.16)",
  rowTintedOverlay: "rgba(26, 34, 56, 0.035)",
  glassSurface: "rgba(245, 236, 218, 0.80)",
  glassElevated: "rgba(245, 236, 218, 0.90)",
  glassPill: "rgba(245, 236, 218, 0.68)",
  glassRim: "rgba(255, 252, 245, 0.68)",
  ambientWarm: "#F7EFE0",
  ambientDeep: "#D8C5A3",
} as const;

/** Dark-mode palette: Thunder Navy (#1A2238) canvas & Tahini Cream (#ECDFC6) ink/actions. */
export const DARK_PALETTE: ThemeColorPalette = {
  background: BRAND_PALETTE.thunderNavy,
  surfaceElevated: "#232C47",
  surfaceMuted: "#2B3554",
  surfacePressed: "#354166",
  textPrimary: BRAND_PALETTE.tahiniCream,
  textSecondary: "#CFC2AA",
  textMuted: "#BEB098",
  textDisabled: "#9E9381",
  borderSubtle: "#343F61",
  borderControl: "#9A8E7B",
  borderFocus: BRAND_PALETTE.tahiniCream,
  accent: BRAND_PALETTE.tahiniCream,
  accentPressed: "#DDD0B6",
  accentText: BRAND_PALETTE.thunderNavy,
  ctaBackground: BRAND_PALETTE.tahiniCream,
  ctaPressed: "#DDD0B6",
  ctaText: BRAND_PALETTE.thunderNavy,
  ctaDisabledBackground: "#2B3554",
  ctaDisabledText: "#BEB098",
  iconPrimary: BRAND_PALETTE.tahiniCream,
  iconSecondary: "#CFC2AA",
  iconOnInverse: BRAND_PALETTE.thunderNavy,
  desktopCanvas: "#111727",
  switchTrack: "#141B2E",
  switchThumb: BRAND_PALETTE.tahiniCream,
  switchActiveText: BRAND_PALETTE.thunderNavy,
  switchInactiveText: BRAND_PALETTE.tahiniCream,
  micSurface: "#232C47",
  micIcon: BRAND_PALETTE.tahiniCream,
  micActiveWave: BRAND_PALETTE.tahiniCream,
  micBorder: "rgba(236, 223, 198, 0.16)",
  hairlineRim: "rgba(236, 223, 198, 0.14)",
  sheetBackdrop: "rgba(10, 14, 24, 0.72)",
  sheetSurface: "#212A44",
  dividerSubtle: "#2F3A5B",
  shadowColor: "rgba(9, 13, 24, 0.72)",
  rowTintedOverlay: "rgba(236, 223, 198, 0.04)",
  glassSurface: "rgba(35, 44, 71, 0.80)",
  glassElevated: "rgba(35, 44, 71, 0.90)",
  glassPill: "rgba(35, 44, 71, 0.70)",
  glassRim: "rgba(236, 223, 198, 0.18)",
  ambientWarm: "#273252",
  ambientDeep: "#121829",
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
      background: BRAND_PALETTE.thunderNavy,
      text: BRAND_PALETTE.tahiniCream,
      border: BRAND_PALETTE.thunderNavy,
      borderStyle: "solid",
      iconColor: BRAND_PALETTE.tahiniCream,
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
      background: BRAND_PALETTE.tahiniCream,
      text: BRAND_PALETTE.thunderNavy,
      border: BRAND_PALETTE.tahiniCream,
      borderStyle: "solid",
      iconColor: BRAND_PALETTE.thunderNavy,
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
