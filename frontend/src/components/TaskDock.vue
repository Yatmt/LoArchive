<script setup lang="ts">
import { ref, watch } from "vue";

import { notifyError } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();
const logBox = ref<HTMLElement | null>(null);
const stopping = ref(false);

watch(
  () => task.logs.length,
  () => {
    requestAnimationFrame(() => {
      logBox.value?.scrollTo({ top: logBox.value.scrollHeight });
    });
  },
);

function toggleExpand() {
  task.dockExpanded = !task.dockExpanded;
}

async function onStop() {
  if (stopping.value) return;
  stopping.value = true;
  try {
    await task.stop();
  } catch (e) {
    notifyError(e instanceof Error ? e.message : "停止任务失败");
  } finally {
    stopping.value = false;
  }
}
</script>

<template>
  <section class="task-dock" :class="{ expanded: task.dockExpanded, active: task.running }" aria-label="任务状态">
    <div v-if="task.dockExpanded" class="dock-log">
      <div class="dock-log-header">
        <m3e-icon name="receipt_long" class="log-header-icon"></m3e-icon>
        <span>运行日志</span>
        <span class="dock-log-count">{{ task.logs.length }} 行</span>
      </div>
      <m3e-divider></m3e-divider>
      <div ref="logBox" class="dock-log-body" role="log" aria-live="polite">
        <div v-if="task.logs.length === 0" class="dock-log-empty">暂无日志</div>
        <div v-for="(line, index) in task.logs" :key="index" class="dock-log-line">{{ line }}</div>
      </div>
    </div>

    <div class="dock-bar">
      <m3e-icon-button
        variant="standard"
        :aria-expanded="String(task.dockExpanded)"
        :aria-label="task.dockExpanded ? '收起日志' : '展开日志'"
        :title="task.dockExpanded ? '收起日志' : '展开日志'"
        @click="toggleExpand"
      >
        <m3e-icon :name="task.dockExpanded ? 'keyboard_arrow_down' : 'keyboard_arrow_up'"></m3e-icon>
      </m3e-icon-button>

      <div class="dock-info">
        <template v-if="task.running">
          <m3e-loading-indicator class="dock-loading"></m3e-loading-indicator>
          <span class="dock-title">{{ task.currentTaskLabel }}</span>
          <span class="dock-message">{{ task.message || "运行中..." }}</span>
        </template>
        <template v-else-if="task.error">
          <m3e-icon name="error" filled class="dock-status-icon error"></m3e-icon>
          <span class="dock-title">上次任务失败</span>
          <span class="dock-message">{{ task.error }}</span>
        </template>
        <template v-else>
          <m3e-icon name="check_circle" filled class="dock-status-icon idle"></m3e-icon>
          <span class="dock-message">就绪 · 所有模块可用</span>
        </template>
      </div>

      <div class="dock-progress-wrap" aria-hidden="true">
        <m3e-linear-progress-indicator
          :variant="task.running ? 'wavy' : 'flat'"
          :value="task.progress"
          :max="100"
          class="dock-progress"
        ></m3e-linear-progress-indicator>
      </div>
      <span class="dock-percent">{{ task.progress }}%</span>

      <m3e-button
        v-if="task.running"
        variant="tonal"
        size="small"
        class="m3e-danger-btn"
        :disabled="stopping"
        @click="onStop"
      >
        <m3e-icon slot="icon" name="stop_circle"></m3e-icon>
        {{ stopping ? "停止中" : "停止" }}
      </m3e-button>
    </div>
  </section>
</template>

<style scoped>
.task-dock {
  position: fixed;
  left: 260px;
  right: 0;
  bottom: 0;
  background: var(--md-sys-color-surface-container);
  border-top: 1px solid var(--md-sys-color-outline-variant);
  display: flex;
  flex-direction: column;
  z-index: 100;
}

.task-dock.expanded {
  box-shadow: 0 -8px 28px color-mix(in srgb, var(--md-sys-color-shadow, #000) 16%, transparent);
}

.dock-log {
  height: 248px;
  display: flex;
  flex-direction: column;
  background: var(--md-sys-color-surface-container-low);
}

.dock-log-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 18px;
  font-size: 13px;
  font-weight: 600;
  color: var(--md-sys-color-on-surface);
}

.log-header-icon {
  font-size: 18px;
  color: var(--md-sys-color-primary);
}

.dock-log-count {
  margin-left: auto;
  font-weight: 500;
  font-size: 12px;
  color: var(--md-sys-color-on-surface-variant);
}

.dock-log-body {
  flex: 1;
  overflow-y: auto;
  padding: 10px 18px;
  font-family: Consolas, "Cascadia Mono", "Courier New", monospace;
  font-size: 12px;
  line-height: 1.7;
}

.dock-log-line {
  white-space: pre-wrap;
  word-break: break-all;
  color: var(--md-sys-color-on-surface-variant);
}

.dock-log-empty {
  color: var(--md-sys-color-on-surface-variant);
  opacity: 0.7;
}

.dock-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 18px 8px 10px;
  min-height: 58px;
}

.dock-info {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex: 1;
}

.dock-loading {
  --m3e-loading-indicator-size: 24px;
  flex-shrink: 0;
}

.dock-status-icon.idle {
  color: var(--md-sys-color-primary);
  font-size: 20px;
  flex-shrink: 0;
}

.dock-status-icon.error {
  color: var(--md-sys-color-error);
  font-size: 20px;
  flex-shrink: 0;
}

.dock-title {
  font-weight: 600;
  font-size: 13.5px;
  color: var(--md-sys-color-on-surface);
  flex-shrink: 0;
}

.dock-message {
  color: var(--md-sys-color-on-surface-variant);
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}

.dock-progress-wrap {
  width: 180px;
  flex-shrink: 0;
}

.dock-progress {
  width: 100%;
}

.dock-percent {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--md-sys-color-on-surface-variant);
  width: 40px;
  text-align: right;
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

@media (max-width: 900px) {
  .task-dock {
    left: 80px;
  }

  .dock-progress-wrap {
    width: 100px;
  }

  .dock-message {
    display: none;
  }
}
</style>
