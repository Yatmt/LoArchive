<script setup lang="ts">
import { ref } from "vue";

import AuthHintCallout from "@/components/AuthHintCallout.vue";
import ModeSelect from "@/components/ModeSelect.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const modeOptions = [
  { value: "collection", label: "合集 ID / 链接", icon: "collections_bookmark" },
  { value: "author", label: "作者全部合集", icon: "person_search" },
];

const orderOptions = [
  { value: "asc", label: "正序（从第一章开始）", icon: "arrow_downward" },
  { value: "desc", label: "倒序（最新在前）", icon: "arrow_upward" },
];

const mode = ref<"collection" | "author">("collection");
const targetsText = ref("");
const authorUrl = ref("");
const order = ref<"asc" | "desc">("asc");
const saveImg = ref(true);
const exportEpub = ref(false);
const exportPdf = ref(false);
const rewrite = ref(false);
const starting = ref(false);

function parseTargets(): string[] {
  return targetsText.value
    .split(/\n+/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

function readChecked(e: Event): boolean {
  return Boolean((e.target as HTMLInputElement).checked);
}

async function start() {
  if (mode.value === "collection") {
    const targets = parseTargets();
    if (targets.length === 0) {
      notifyError("请输入至少一个合集 ID 或合集分享链接");
      return;
    }
    starting.value = true;
    try {
      await task.start("post_collection", {
        mode: "collection",
        targets,
        author_url: "",
        order: order.value,
        save_img: saveImg.value,
        rewrite: rewrite.value,
        export_epub: exportEpub.value,
        export_pdf: exportPdf.value,
      });
      notifySuccess("合集下载任务已启动");
    } catch (e) {
      notifyError(e instanceof Error ? e.message : String(e));
    } finally {
      starting.value = false;
    }
    return;
  }

  if (!authorUrl.value.trim()) {
    notifyError("请输入作者主页链接或作者 ID");
    return;
  }
  starting.value = true;
  try {
    await task.start("post_collection", {
      mode: "author",
      targets: [],
      author_url: authorUrl.value.trim(),
      order: order.value,
      save_img: saveImg.value,
      rewrite: rewrite.value,
      export_epub: exportEpub.value,
      export_pdf: exportPdf.value,
    });
    notifySuccess("合集下载任务已启动");
  } catch (e) {
    notifyError(e instanceof Error ? e.message : String(e));
  } finally {
    starting.value = false;
  }
}
</script>

<template>
  <div class="panel-stack">
    <PageHeader
      icon="collections_bookmark"
      title="合集下载"
      subtitle="通过 Lofter 移动端合集接口批量下载合集文章与图片，支持目录、EPUB 与 PDF 导出"
    />

    <AuthHintCallout />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="form-group">
          <span class="form-group-label">下载方式</span>
          <ModeSelect v-model="mode" :options="modeOptions" label="下载方式" :disabled="starting" />
        </div>
      </div>
    </m3e-card>

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field v-if="mode === 'collection'" variant="outlined" class="full-width">
          <label slot="label" for="collection-targets">合集 ID 或分享链接（每行一个）</label>
          <textarea
            id="collection-targets"
            v-model="targetsText"
            rows="4"
            placeholder="20763900&#10;https://www.lofter.com/collection/20763900"
            :disabled="starting"
          ></textarea>
          <span slot="hint">
            支持纯数字合集 ID，或 Lofter App / 网页复制的合集分享链接；多个合集可换行或用逗号分隔
          </span>
        </m3e-form-field>

        <m3e-form-field v-else variant="outlined" class="full-width">
          <label slot="label" for="collection-author-url">作者主页链接或作者 ID</label>
          <m3e-icon slot="prefix" name="person"></m3e-icon>
          <input
            id="collection-author-url"
            v-model="authorUrl"
            type="text"
            placeholder="https://用户名.lofter.com/ 或 用户名"
            :disabled="starting"
          />
          <span slot="hint">自动获取该作者的全部合集并依次下载（建议先在设置中配置登录信息）</span>
        </m3e-form-field>

        <div class="form-group">
          <span class="form-group-label">章节排序</span>
          <ModeSelect v-model="order" :options="orderOptions" label="章节排序" :disabled="starting" />
        </div>

        <div class="form-group">
          <span class="form-group-label">保存选项</span>
          <div class="check-grid">
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveImg"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveImg = readChecked(e))"
              ></m3e-checkbox>
              <span>下载图片</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="exportEpub"
                :disabled="starting || undefined"
                @change="(e: Event) => (exportEpub = readChecked(e))"
              ></m3e-checkbox>
              <span>导出 EPUB</span>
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
                :checked="rewrite"
                :disabled="starting || undefined"
                @change="(e: Event) => (rewrite = readChecked(e))"
              ></m3e-checkbox>
              <span>覆盖已存在文件</span>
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
          {{ starting ? "正在启动..." : task.running ? "已有任务运行中" : "开始下载合集" }}
        </m3e-button>
      </div>
    </m3e-card>
  </div>
</template>
