<script setup lang="ts">
import { computed } from "vue";

import AppLogo from "@/components/AppLogo.vue";
import { useSettingsStore } from "@/stores/settings";
import { useTaskStore } from "@/stores/task";
import { useUiStore, type ViewName } from "@/stores/ui";

const ui = useUiStore();
const task = useTaskStore();
const settings = useSettingsStore();

interface NavItem {
  view: ViewName;
  label: string;
  shortLabel: string;
  icon: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const sections: NavSection[] = [
  {
    title: "Lofter",
    items: [
      { view: "lst", label: "喜欢 / 推荐 / Tag", shortLabel: "收藏", icon: "favorite" },
      { view: "author-img", label: "作者图片", shortLabel: "图片", icon: "image" },
      { view: "author-txt", label: "作者文章", shortLabel: "文章", icon: "edit_note" },
      { view: "collection", label: "合集下载", shortLabel: "合集", icon: "collections_bookmark" },
      { view: "single", label: "单篇保存", shortLabel: "单篇", icon: "attach_file" },
    ],
  },
  {
    title: "AO3",
    items: [{ view: "ao3", label: "AO3 文章", shortLabel: "AO3", icon: "auto_stories" }],
  },
  {
    title: "系统",
    items: [
      { view: "history", label: "下载历史", shortLabel: "历史", icon: "history" },
      { view: "settings", label: "设置", shortLabel: "设置", icon: "settings" },
    ],
  },
];

const allItems = sections.flatMap((section) => section.items);

const statusText = computed(() => (task.running ? "运行中" : "就绪"));
const authText = computed(() => (settings.config.has_auth ? "已配置" : "未配置"));
</script>

<template>
  <!-- 宽屏导航抽屉（MD3E Navigation Menu） -->
  <aside class="sidebar-desktop" aria-label="功能导航">
    <div class="brand">
      <div class="brand-icon" aria-hidden="true">
        <AppLogo :size="24" />
      </div>
      <div class="brand-text">
        <h1>LoArchive</h1>
        <p>Lofter &amp; AO3 存档工具</p>
      </div>
    </div>

    <div class="nav-scroll">
      <m3e-nav-menu class="nav-menu">
        <m3e-nav-menu-item-group v-for="section in sections" :key="section.title">
          <span slot="label">{{ section.title }}</span>
          <m3e-nav-menu-item
            v-for="item in section.items"
            :key="item.view"
            :selected="ui.currentView === item.view"
            @click="ui.switchView(item.view)"
          >
            <m3e-icon slot="icon" :name="item.icon"></m3e-icon>
            <m3e-icon slot="selected-icon" :name="item.icon" filled></m3e-icon>
            <span slot="label">{{ item.label }}</span>
          </m3e-nav-menu-item>
        </m3e-nav-menu-item-group>
      </m3e-nav-menu>
    </div>

    <div class="sidebar-footer">
      <m3e-card variant="filled" class="status-card">
        <div class="status-inner">
          <div class="status-row">
            <span>运行状态</span>
            <span class="status-value">
              <span class="status-dot" :class="{ running: task.running }" aria-hidden="true"></span>
              {{ statusText }}
            </span>
          </div>
          <div class="status-row">
            <span>登录状态</span>
            <span class="status-value" :class="{ configured: settings.config.has_auth }">
              {{ authText }}
            </span>
          </div>
        </div>
      </m3e-card>
    </div>
  </aside>

  <!-- 窄屏导航栏（MD3E Navigation Rail） -->
  <aside class="sidebar-compact" aria-label="功能导航">
    <div class="compact-brand" title="LoArchive">
      <div class="brand-icon compact" aria-hidden="true">
        <AppLogo :size="20" />
      </div>
    </div>
    <m3e-nav-rail mode="compact" class="compact-rail">
      <m3e-nav-item
        v-for="item in allItems"
        :key="item.view"
        :selected="ui.currentView === item.view"
        @click="ui.switchView(item.view)"
      >
        <m3e-icon slot="icon" :name="item.icon"></m3e-icon>
        <m3e-icon slot="selected-icon" :name="item.icon" filled></m3e-icon>
        {{ item.shortLabel }}
      </m3e-nav-item>
    </m3e-nav-rail>
  </aside>
</template>

<style scoped>
.sidebar-desktop {
  width: 260px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--md-sys-color-surface-container-low);
  border-right: 1px solid var(--md-sys-color-outline-variant);
  padding: 20px 12px 16px;
  gap: 14px;
  min-height: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 2px 10px 6px;
}

.brand-icon {
  width: 44px;
  height: 44px;
  border-radius: var(--md-sys-shape-corner-large, 16px);
  background: var(--md-sys-color-primary);
  color: var(--md-sys-color-on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.brand-icon.compact {
  width: 40px;
  height: 40px;
  border-radius: var(--md-sys-shape-corner-medium, 12px);
}

.brand-text h1 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.01em;
  color: var(--md-sys-color-on-surface);
}

.brand-text p {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--md-sys-color-on-surface-variant);
}

.nav-scroll {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.nav-menu {
  width: 100%;
}

.sidebar-footer {
  flex-shrink: 0;
  padding: 0 4px;
}

.status-card {
  display: block;
  width: 100%;
  --m3e-card-shape: var(--md-sys-shape-corner-large, 16px);
}

.status-inner {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 12.5px;
}

.status-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: var(--md-sys-color-on-surface-variant);
}

.status-value {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--md-sys-color-on-surface);
  font-weight: 600;
}

.status-value.configured {
  color: var(--md-sys-color-primary);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--md-sys-color-outline);
}

.status-dot.running {
  background: var(--md-sys-color-primary);
  animation: pulse 1.6s ease-in-out infinite;
}

@keyframes pulse {
  50% {
    opacity: 0.4;
  }
}

.sidebar-compact {
  display: none;
}

@media (max-width: 900px) {
  .sidebar-desktop {
    display: none;
  }

  .sidebar-compact {
    width: 80px;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    background: var(--md-sys-color-surface-container-low);
    border-right: 1px solid var(--md-sys-color-outline-variant);
    padding: 14px 0 88px;
    gap: 10px;
    overflow-y: auto;
  }

  .compact-brand {
    display: flex;
    justify-content: center;
  }

  .compact-rail {
    background: transparent;
  }
}
</style>
