/** Material Design 3 Expressive 主题配置（种子色 #00AEC9）。
 *
 * 通过 <m3e-theme> 动态派生完整的 MD3E 色彩、层次与动效系统，
 * 支持浅色（默认）、深色与黑白高对比度三套外观模式。
 */

export type ThemeName = "light" | "dark" | "bw";

export type M3eColorScheme = "light" | "dark" | "auto";
export type M3eThemeVariant = "tonal-spot" | "monochrome" | "expressive" | "fidelity";
export type M3eContrastLevel = "standard" | "medium" | "high";
export type M3eMotionScheme = "expressive" | "standard";

/** 应用默认种子色 */
export const THEME_SEED_COLOR = "#00AEC9";

export interface M3eThemeConfig {
  color: string;
  scheme: M3eColorScheme;
  variant: M3eThemeVariant;
  contrast: M3eContrastLevel;
  motion: M3eMotionScheme;
}

export const M3E_THEMES: Record<ThemeName, M3eThemeConfig> = {
  light: {
    color: THEME_SEED_COLOR,
    scheme: "light",
    variant: "tonal-spot",
    contrast: "standard",
    motion: "expressive",
  },
  dark: {
    color: THEME_SEED_COLOR,
    scheme: "dark",
    variant: "tonal-spot",
    contrast: "standard",
    motion: "expressive",
  },
  bw: {
    color: THEME_SEED_COLOR,
    scheme: "light",
    variant: "monochrome",
    contrast: "high",
    motion: "expressive",
  },
};

export const THEME_LABELS: Record<ThemeName, string> = {
  light: "默认",
  dark: "深色",
  bw: "黑白块",
};
