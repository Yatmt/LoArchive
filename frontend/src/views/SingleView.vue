<script setup lang="ts">
import { ref } from "vue";

import AuthHintCallout from "@/components/AuthHintCallout.vue";
import ModeSelect from "@/components/ModeSelect.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const modeOptions = [
  { value: "img", label: "保存图片", icon: "image" },
  { value: "txt", label: "保存文章", icon: "edit_note" },
];

const mode = ref("img");
const urlsText = ref("");
const starting = ref(false);

function parseUrls(): string[] {
  return urlsText.value
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

async function start() {
  const urls = parseUrls();
  if (urls.length === 0) {
    notifyError("请输入至少一个链接");
    return;
  }
  starting.value = true;
  try {
    await task.start(mode.value === "img" ? "single_img" : "single_txt", { urls });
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
    <PageHeader icon="attach_file" title="单篇保存" subtitle="精确保存单篇博客的图片或文章" />

    <AuthHintCallout />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="form-group">
          <span class="form-group-label">保存类型</span>
          <ModeSelect v-model="mode" :options="modeOptions" label="保存类型" :disabled="starting" />
        </div>
      </div>
    </m3e-card>

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="single-urls">博客链接（每行一个）</label>
          <textarea
            id="single-urls"
            v-model="urlsText"
            rows="5"
            placeholder="https://用户名.lofter.com/post/xxx&#10;https://用户名.lofter.com/post/yyy"
            :disabled="starting"
          ></textarea>
        </m3e-form-field>

        <m3e-button
          variant="filled"
          size="medium"
          class="submit-action"
          :disabled="starting || task.running || undefined"
          @click="start"
        >
          <m3e-icon slot="icon" name="rocket_launch"></m3e-icon>
          {{ starting ? "正在启动..." : task.running ? "已有任务运行中" : "开始保存" }}
        </m3e-button>
      </div>
    </m3e-card>
  </div>
</template>
