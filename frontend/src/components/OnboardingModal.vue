<script setup lang="ts">
import { ref } from "vue";

import AppLogo from "@/components/AppLogo.vue";

const props = defineProps<{ show: boolean }>();
const emit = defineEmits<{ done: [] }>();

const step = ref(1);
const TOTAL_STEPS = 3;

interface StepContent {
  title: string;
  items: { icon: string; heading: string; text: string }[];
}

const steps: StepContent[] = [
  {
    title: "主要功能",
    items: [
      { icon: "favorite", heading: "Lofter 内容爬取", text: "保存喜欢、推荐、Tag 内容，支持图片和文章批量下载" },
      { icon: "auto_stories", heading: "AO3 文章下载", text: "下载 AO3 作品、系列、作者全部文章，支持导出 PDF / EPUB" },
      { icon: "bookmark", heading: "PDF 导出", text: "将下载的内容转换为清晰排版的 PDF 文件" },
    ],
  },
  {
    title: "配置登录信息",
    items: [
      { icon: "key", heading: "获取授权码", text: "打开 Lofter 网页版 → 按 F12 打开开发者工具 → Application → Cookies" },
      { icon: "edit_note", heading: "填写配置", text: "在「设置」页面选择登录方式，粘贴对应的授权码" },
      { icon: "auto_awesome", heading: "AO3 无需配置", text: "AO3 功能无需登录，可直接使用" },
    ],
  },
  {
    title: "开始使用",
    items: [
      { icon: "looks_one", heading: "选择功能", text: "从左侧导航选择需要的功能模块" },
      { icon: "looks_two", heading: "填写链接", text: "粘贴要爬取的页面链接，按需选择保存格式" },
      { icon: "rocket_launch", heading: "开始爬取", text: "点击开始按钮，进度与日志会显示在底部任务坞" },
    ],
  },
];

function prev() {
  if (step.value > 1) step.value -= 1;
}

function next() {
  if (step.value < TOTAL_STEPS) {
    step.value += 1;
  } else {
    finish();
  }
}

function finish() {
  localStorage.setItem("loarchive_onboarding_done", "1");
  emit("done");
}
</script>

<template>
  <m3e-dialog :open="props.show" disable-close class="onboarding-dialog">
    <div slot="header" class="onb-header">
      <span class="onb-logo" aria-hidden="true">
        <AppLogo :size="26" />
      </span>
      <div>
        <div class="onb-title">欢迎使用 LoArchive</div>
        <div class="onb-sub">Lofter &amp; AO3 内容存档工具</div>
      </div>
    </div>

    <div class="onb-body">
      <div class="onb-step-heading">
        <span class="onb-step-pill">步骤 {{ step }} / {{ TOTAL_STEPS }}</span>
        <span class="onb-step-name">{{ steps[step - 1]!.title }}</span>
      </div>

      <m3e-list class="onb-list">
        <m3e-list-item v-for="item in steps[step - 1]!.items" :key="item.heading">
          <m3e-icon slot="leading" :name="item.icon" filled class="onb-item-icon"></m3e-icon>
          <span>{{ item.heading }}</span>
          <span slot="supporting-text">{{ item.text }}</span>
        </m3e-list-item>
      </m3e-list>
    </div>

    <div slot="actions" class="onb-footer">
      <div class="onb-dots" aria-hidden="true">
        <span v-for="i in TOTAL_STEPS" :key="i" class="onb-dot" :class="{ active: step === i }"></span>
      </div>
      <div class="onb-actions">
        <m3e-button variant="text" @click="finish">跳过</m3e-button>
        <m3e-button v-if="step > 1" variant="outlined" @click="prev">上一步</m3e-button>
        <m3e-button variant="filled" @click="next">
          {{ step < TOTAL_STEPS ? "下一步" : "开始使用" }}
        </m3e-button>
      </div>
    </div>
  </m3e-dialog>
</template>

<style scoped>
.onboarding-dialog {
  --m3e-dialog-max-width: 540px;
}

.onb-header {
  display: flex;
  align-items: center;
  gap: 14px;
}

.onb-logo {
  width: 48px;
  height: 48px;
  border-radius: var(--md-sys-shape-corner-large, 16px);
  background: var(--md-sys-color-primary-container);
  color: var(--md-sys-color-on-primary-container);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.onb-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--md-sys-color-on-surface);
}

.onb-sub {
  font-size: 13px;
  font-weight: 400;
  color: var(--md-sys-color-on-surface-variant);
  margin-top: 2px;
}

.onb-body {
  min-height: 220px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.onb-step-heading {
  display: flex;
  align-items: center;
  gap: 10px;
}

.onb-step-pill {
  padding: 3px 10px;
  border-radius: var(--md-sys-shape-corner-full, 999px);
  background: var(--md-sys-color-secondary-container);
  color: var(--md-sys-color-on-secondary-container);
  font-size: 12px;
  font-weight: 600;
}

.onb-step-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--md-sys-color-on-surface);
}

.onb-list {
  --m3e-list-container-color: transparent;
}

.onb-item-icon {
  color: var(--md-sys-color-primary);
}

.onb-footer {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.onb-dots {
  display: flex;
  gap: 6px;
}

.onb-dot {
  width: 8px;
  height: 8px;
  border-radius: var(--md-sys-shape-corner-full, 999px);
  background: var(--md-sys-color-outline-variant);
  transition: width 0.25s ease, background 0.25s ease;
}

.onb-dot.active {
  width: 24px;
  background: var(--md-sys-color-primary);
}

.onb-actions {
  display: flex;
  gap: 8px;
}
</style>
