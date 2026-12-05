import { computed, ref, watchEffect } from "vue";

import { M3E_THEMES, type ThemeName } from "@/themes";

const STORAGE_KEY = "loarchive_theme";

function loadInitial(): ThemeName {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "light" || saved === "dark" || saved === "bw") return saved;
  } catch {
    // 隐私模式等场景下忽略存储错误
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

const current = ref<ThemeName>(loadInitial());

function setTheme(theme: ThemeName) {
  current.value = theme;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // 忽略存储异常
  }
}

watchEffect(() => {
  const root = document.documentElement;
  root.dataset.theme = current.value;
  root.style.colorScheme = current.value === "dark" ? "dark" : "light";
});

export function useTheme() {
  const themeName = computed(() => current.value);
  const m3eTheme = computed(() => M3E_THEMES[current.value]);
  return { themeName, m3eTheme, setTheme };
}
