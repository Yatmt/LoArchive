<script setup lang="ts">
import { reactive, ref } from "vue";

import AuthHintCallout from "@/components/AuthHintCallout.vue";
import ModeSelect from "@/components/ModeSelect.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const modeOptions = [
  { value: "like2", label: "我的喜欢", icon: "favorite" },
  { value: "share", label: "我的推荐", icon: "outbox" },
  { value: "tag", label: "Tag 内容", icon: "sell" },
];

const mode = ref("like2");
const url = ref("");
const startTime = ref("");
const exportingPdf = ref(false);
const saveMode = reactive({ img: true, article: true, text: true, longArticle: true });
const starting = ref(false);

function validate(): string | null {
  if (!url.value.trim()) return "请输入链接地址";
  if (!saveMode.img && !saveMode.article && !saveMode.text && !saveMode.longArticle) {
    return "请至少选择一种保存内容";
  }
  return null;
}

async function start() {
  const problem = validate();
  if (problem) {
    notifyError(problem);
    return;
  }
  starting.value = true;
  try {
    await task.start("like_share_tag", {
      url: url.value.trim(),
      mode: mode.value,
      save_mode: {
        img: saveMode.img ? 1 : 0,
        article: saveMode.article ? 1 : 0,
        text: saveMode.text ? 1 : 0,
        "long article": saveMode.longArticle ? 1 : 0,
      },
      start_time: startTime.value || "",
      export_pdf: exportingPdf.value,
    });
    notifySuccess("任务已启动");
  } catch (e) {
    notifyError(e instanceof Error ? e.message : String(e));
  } finally {
    starting.value = false;
  }
}

function readChecked(e: Event): boolean {
  return Boolean((e.target as HTMLInputElement).checked);
}
</script>

<template>
  <div class="panel-stack">
    <PageHeader icon="favorite" title="喜欢 / 推荐 / Tag" subtitle="批量保存 Lofter 收藏、推荐与 Tag 内容" />

    <AuthHintCallout />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="form-group">
          <span class="form-group-label">爬取模式</span>
          <ModeSelect v-model="mode" :options="modeOptions" label="爬取模式" :disabled="starting" />
        </div>
      </div>
    </m3e-card>

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="lst-url">链接地址</label>
          <m3e-icon slot="prefix" name="link"></m3e-icon>
          <input
            id="lst-url"
            v-model="url"
            type="url"
            placeholder="https://你的用户名.lofter.com/ 或 Tag 链接"
            :disabled="starting"
          />
          <span slot="hint">喜欢 / 推荐模式填写个人主页链接，Tag 模式填写 Tag 页面链接</span>
        </m3e-form-field>

        <div class="form-group">
          <span class="form-group-label">保存内容</span>
          <div class="check-grid">
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveMode.img"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveMode.img = readChecked(e))"
              ></m3e-checkbox>
              <span>图片</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveMode.article"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveMode.article = readChecked(e))"
              ></m3e-checkbox>
              <span>文章</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveMode.text"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveMode.text = readChecked(e))"
              ></m3e-checkbox>
              <span>文本</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="saveMode.longArticle"
                :disabled="starting || undefined"
                @change="(e: Event) => (saveMode.longArticle = readChecked(e))"
              ></m3e-checkbox>
              <span>长文章</span>
            </label>
            <label class="check-item" :class="{ disabled: starting }">
              <m3e-checkbox
                :checked="exportingPdf"
                :disabled="starting || undefined"
                @change="(e: Event) => (exportingPdf = readChecked(e))"
              ></m3e-checkbox>
              <span>导出 PDF</span>
            </label>
          </div>
        </div>

        <m3e-form-field variant="outlined" float-label="always" class="date-field">
          <label slot="label" for="lst-start-time">开始时间（可选）</label>
          <input id="lst-start-time" v-model="startTime" type="date" :disabled="starting" />
          <span slot="hint">留空表示不限制时间</span>
        </m3e-form-field>

        <m3e-button
          variant="filled"
          size="medium"
          class="submit-action"
          :disabled="starting || task.running || undefined"
          @click="start"
        >
          <m3e-icon slot="icon" name="rocket_launch"></m3e-icon>
          {{ starting ? "正在启动..." : task.running ? "已有任务运行中" : "开始爬取" }}
        </m3e-button>
      </div>
    </m3e-card>
  </div>
</template>

<style scoped>
.date-field {
  width: 100%;
  max-width: 280px;
}
</style>
