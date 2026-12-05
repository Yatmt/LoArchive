<script setup lang="ts">
/** 未配置 Lofter 登录授权码时的统一提示条。 */

import { computed } from "vue";

import { useSettingsStore } from "@/stores/settings";
import { useUiStore } from "@/stores/ui";

const settings = useSettingsStore();
const ui = useUiStore();

const visible = computed(() => !settings.config.has_auth);
</script>

<template>
  <m3e-callout v-if="visible" variant="tertiary" class="auth-callout">
    <m3e-icon slot="icon" name="key"></m3e-icon>
    <span slot="label">需要配置登录授权码</span>
    <div class="auth-callout-body">
      <span>使用 Lofter 功能前需要先在设置页填写浏览器 Cookie 授权码。</span>
      <m3e-button variant="tonal" size="small" @click="ui.switchView('settings')">
        <m3e-icon slot="icon" name="settings"></m3e-icon>
        前往设置
      </m3e-button>
    </div>
  </m3e-callout>
</template>

<style scoped>
.auth-callout {
  display: block;
  width: 100%;
}

.auth-callout-body {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
