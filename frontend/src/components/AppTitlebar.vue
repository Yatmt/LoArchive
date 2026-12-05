<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";

import AppLogo from "@/components/AppLogo.vue";
import { isTauri } from "@/composables/usePlatform";

const maximized = ref(false);
let appWindow: any = null;
let unlistenResize: (() => void) | null = null;
let disposed = false;

async function toggleMaximize() {
  if (!appWindow) return;
  const isMax = await appWindow.isMaximized();
  if (isMax) {
    await appWindow.unmaximize();
    maximized.value = false;
  } else {
    await appWindow.maximize();
    maximized.value = true;
  }
}

onMounted(async () => {
  if (!isTauri.value) return;
  try {
    const tauri = (window as any).__TAURI__;
    if (tauri?.window) {
      appWindow = tauri.window.getCurrentWindow();
    } else {
      const { getCurrentWindow } = await import("@tauri-apps/api/window");
      appWindow = getCurrentWindow();
    }
    if (disposed) return;
    maximized.value = await appWindow.isMaximized();
    const unlisten = await appWindow.onResized(async () => {
      if (!disposed && appWindow) {
        maximized.value = await appWindow.isMaximized();
      }
    });
    if (typeof unlisten === "function") {
      if (disposed) {
        unlisten();
      } else {
        unlistenResize = unlisten;
      }
    }
  } catch (e) {
    console.error("Tauri 窗口控制初始化失败:", e);
  }
});

onUnmounted(() => {
  disposed = true;
  if (unlistenResize) {
    unlistenResize();
    unlistenResize = null;
  }
});
</script>

<template>
  <header v-if="isTauri" class="titlebar" data-tauri-drag-region>
    <div class="titlebar-brand" data-tauri-drag-region>
      <span class="titlebar-logo">
        <AppLogo :size="15" />
      </span>
      <span class="titlebar-name">LoArchive</span>
    </div>
    <div class="titlebar-actions">
      <button class="titlebar-btn" type="button" title="最小化" aria-label="最小化" @click="appWindow?.minimize()">
        <m3e-icon name="minimize"></m3e-icon>
      </button>
      <button
        class="titlebar-btn"
        type="button"
        :title="maximized ? '还原' : '最大化'"
        :aria-label="maximized ? '还原' : '最大化'"
        @click="toggleMaximize"
      >
        <m3e-icon :name="maximized ? 'filter_none' : 'crop_square'"></m3e-icon>
      </button>
      <button class="titlebar-btn titlebar-close" type="button" title="关闭" aria-label="关闭" @click="appWindow?.close()">
        <m3e-icon name="close"></m3e-icon>
      </button>
    </div>
  </header>
</template>

<style scoped>
.titlebar {
  height: 40px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--md-sys-color-surface-container);
  border-bottom: 1px solid var(--md-sys-color-outline-variant);
  user-select: none;
  padding-left: 14px;
}

.titlebar-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 100%;
  flex: 1;
}

.titlebar-logo {
  width: 24px;
  height: 24px;
  border-radius: var(--md-sys-shape-corner-small, 8px);
  background: var(--md-sys-color-primary);
  color: var(--md-sys-color-on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.titlebar-name {
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--md-sys-color-on-surface);
}

.titlebar-actions {
  display: flex;
  height: 100%;
}

.titlebar-btn {
  width: 46px;
  height: 100%;
  border: none;
  background: transparent;
  color: var(--md-sys-color-on-surface-variant);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.titlebar-btn m3e-icon {
  font-size: 16px;
}

.titlebar-btn:hover {
  background: var(--md-sys-color-surface-container-high);
  color: var(--md-sys-color-on-surface);
}

.titlebar-close:hover {
  background: var(--md-sys-color-error);
  color: var(--md-sys-color-on-error);
}
</style>
