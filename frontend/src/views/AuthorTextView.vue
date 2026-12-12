<script setup lang="ts">
import { ref } from "vue";

import AuthHintCallout from "@/components/AuthHintCallout.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const authorUrl = ref("");
const starting = ref(false);

async function start() {
  if (!authorUrl.value.trim()) {
    notifyError("请输入作者主页链接");
    return;
  }
  starting.value = true;
  try {
    await task.start("author_txt", { author_url: authorUrl.value.trim() });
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
    <PageHeader icon="edit_note" title="作者文章" subtitle="下载指定作者的全部文章" />

    <AuthHintCallout />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="author-txt-url">作者主页链接</label>
          <m3e-icon slot="prefix" name="person"></m3e-icon>
          <input
            id="author-txt-url"
            v-model="authorUrl"
            type="url"
            placeholder="https://用户名.lofter.com/"
            :disabled="starting"
          />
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
