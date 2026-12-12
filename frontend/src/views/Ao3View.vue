<script setup lang="ts">
import { ref } from "vue";

import ModeSelect from "@/components/ModeSelect.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const modeOptions = [
  { value: "work", label: "单篇作品", icon: "menu_book" },
  { value: "series", label: "系列", icon: "auto_stories" },
  { value: "author", label: "作者", icon: "person" },
  { value: "tag", label: "Tag", icon: "sell" },
];

const mode = ref("work");
const urlsText = ref("");
const maxPages = ref(5);
const downloadChapters = ref(true);
const saveMetadata = ref(true);
const exportPdf = ref(false);
const exportEpub = ref(false);
const starting = ref(false);

function parseUrls(): string[] {
  return urlsText.value
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

function readChecked(e: Event): boolean {
  return Boolean((e.target as HTMLInputElement).checked);
}

async function start() {
  const urls = parseUrls();
  if (urls.length === 0) {
    notifyError("请输入至少一个 AO3 链接");
    return;
  }
  const pages = Math.trunc(Number(maxPages.value));
  if (!Number.isFinite(pages) || pages < 1 || pages > 50) {
    notifyError("最大页数需在 1 到 50 之间");
    return;
  }
  starting.value = true;
  try {
    await task.start("ao3", {
      urls,
      mode: mode.value,
      download_chapters: downloadChapters.value,
      save_metadata: saveMetadata.value,
      export_pdf: exportPdf.value,
      export_epub: exportEpub.value,
      max_pages: pages,
    });
    notifySuccess("任务已启动");
  } catch (e) {
    notifyError(e instanceof Error ? e.message : String(e));
  } finally {
    starting.value = false;
  }
}
</script>

<template>
  <div class="panel-stack">
    <PageHeader icon="auto_stories" title="AO3 文章" subtitle="下载 AO3 作品，支持 PDF / EPUB 导出，无需登录" />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="form-group">
          <span class="form-group-label">下载模式</span>
          <ModeSelect v-model="mode" :options="modeOptions" label="下载模式" :disabled="starting" />
        </div>
      </div>
    </m3e-card>

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="ao3-urls">AO3 链接（每行一个）</label>
          <textarea
            id="ao3-urls"
            v-model="urlsText"
            rows="4"
            placeholder="https://archiveofourown.org/works/12345678"
            :disabled="starting"
          ></textarea>
        </m3e-form-field>

        <m3e-form-field variant="outlined" class="pages-field">
          <label slot="label" for="ao3-max-pages">最大页数</label>
          <input
            id="ao3-max-pages"
            v-model.number="maxPages"
            type="number"
            min="1"
            max="50"
            :disabled="starting"
          />
          <span slot="hint">用于 Tag / 作者模式，限制爬取的页数（1–50）</span>
        </m3e-form-field>

        <div class="form-group">
          <span class="form-group-label">下载选项</span>
          <div class="check-grid">
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="downloadChapters"
                :disabled="starting || undefined"
                @change="(e: Event) => (downloadChapters = readChecked(e))"
              ></m3e-checkbox>
              <span>全部章节</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveMetadata"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveMetadata = readChecked(e))"
              ></m3e-checkbox>
              <span>元数据</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="exportPdf"
                :disabled="starting || undefined"
                @change="(e: Event) => (exportPdf = readChecked(e))"
              ></m3e-checkbox>
              <span>导出 PDF</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="exportEpub"
                :disabled="starting || undefined"
                @change="(e: Event) => (exportEpub = readChecked(e))"
              ></m3e-checkbox>
              <span>导出 EPUB</span>
            </label>
          </div>
        </div>

        <m3e-button
          variant="filled"
          size="medium"
          class="submit-action"
          :disabled="starting || task.running || undefined"
          @click="start"
        >
          <m3e-icon slot="icon" name="rocket_launch"></m3e-icon>
          {{ starting ? "正在启动..." : task.running ? "已有任务运行中" : "开始下载" }}
        </m3e-button>
      </div>
    </m3e-card>
  </div>
</template>

<style scoped>
.pages-field {
  width: 100%;
  max-width: 240px;
}
</style>
