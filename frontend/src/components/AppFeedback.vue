<script setup lang="ts">
/** 全局对话框宿主：渲染危险操作确认弹窗与新版本更新弹窗，自动继承 <m3e-theme> 主题。 */

import { confirmState, updateDialogState } from "@/services/feedback";

function closeConfirm() {
  if (confirmState.loading) return;
  confirmState.open = false;
}

async function handleConfirm() {
  if (!confirmState.onConfirm || confirmState.loading) return;
  confirmState.loading = true;
  try {
    await confirmState.onConfirm();
    confirmState.open = false;
  } finally {
    confirmState.loading = false;
  }
}

function closeUpdate() {
  updateDialogState.open = false;
}

function handleSkipUpdate() {
  updateDialogState.onSkip?.();
  updateDialogState.open = false;
}

function handleDownloadUpdate() {
  updateDialogState.onDownload?.();
  updateDialogState.open = false;
}
</script>

<template>
  <m3e-dialog
    :open="confirmState.open"
    alert
    :disable-close="confirmState.loading"
    @closed="confirmState.open = false"
  >
    <span slot="header">{{ confirmState.title }}</span>
    <p class="dialog-message">{{ confirmState.content }}</p>
    <div slot="actions" class="dialog-actions">
      <m3e-button variant="text" :disabled="confirmState.loading" @click="closeConfirm">
        {{ confirmState.negativeText }}
      </m3e-button>
      <m3e-button
        variant="filled"
        :class="{ 'm3e-danger-btn': confirmState.danger }"
        :disabled="confirmState.loading"
        @click="handleConfirm"
      >
        {{ confirmState.loading ? "处理中..." : confirmState.positiveText }}
      </m3e-button>
    </div>
  </m3e-dialog>

  <m3e-dialog :open="updateDialogState.open" @closed="closeUpdate">
    <span slot="header">发现新版本 v{{ updateDialogState.latest }}</span>
    <p class="dialog-message">
      当前版本为 v{{ updateDialogState.current }}，可以前往 GitHub Releases 页面下载最新版本。
    </p>
    <div slot="actions" class="dialog-actions">
      <m3e-button variant="text" @click="handleSkipUpdate">忽略此版本</m3e-button>
      <m3e-button variant="outlined" @click="closeUpdate">稍后再说</m3e-button>
      <m3e-button variant="filled" @click="handleDownloadUpdate">
        <m3e-icon slot="icon" name="open_in_new"></m3e-icon>
        前往下载
      </m3e-button>
    </div>
  </m3e-dialog>
</template>

<style scoped>
.dialog-message {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  color: var(--md-sys-color-on-surface-variant);
  max-width: 420px;
}

.dialog-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  flex-wrap: wrap;
}
</style>
