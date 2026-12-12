<script setup lang="ts">
import { ref } from "vue";

import AuthHintCallout from "@/components/AuthHintCallout.vue";
import PageHeader from "@/components/PageHeader.vue";
import { notifyError, notifySuccess } from "@/services/feedback";
import { useTaskStore } from "@/stores/task";

const task = useTaskStore();

const authorUrl = ref("");
const startTime = ref("");
const endTime = ref("");
const starting = ref(false);

async function start() {
  if (!authorUrl.value.trim()) {
    notifyError("请输入作者主页链接");
    return;
  }
  if (startTime.value && endTime.value && startTime.value > endTime.value) {
    notifyError("开始时间不能晚于结束时间");
    return;
  }
  starting.value = true;
  try {
    await task.start("author_img", {
      author_url: authorUrl.value.trim(),
      start_time: startTime.value || "",
      end_time: endTime.value || "",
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
    <PageHeader icon="image" title="作者图片" subtitle="下载指定作者的全部图片博客" />

    <AuthHintCallout />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="author-img-url">作者主页链接</label>
          <m3e-icon slot="prefix" name="person"></m3e-icon>
          <input
            id="author-img-url"
            v-model="authorUrl"
            type="url"
            placeholder="https://用户名.lofter.com/"
            :disabled="starting"
          />
        </m3e-form-field>

        <div class="form-group">
          <span class="form-group-label">时间范围（可选）</span>
          <div class="date-pair">
            <m3e-form-field variant="outlined" float-label="always">
              <label slot="label" for="author-img-start">开始时间</label>
              <input id="author-img-start" v-model="startTime" type="date" :disabled="starting" />
            </m3e-form-field>
            <m3e-form-field variant="outlined" float-label="always">
              <label slot="label" for="author-img-end">结束时间</label>
              <input id="author-img-end" v-model="endTime" type="date" :disabled="starting" />
            </m3e-form-field>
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
          {{ starting ? "正在启动..." : task.running ? "已有任务运行中" : "开始爬取" }}
        </m3e-button>
      </div>
    </m3e-card>
  </div>
</template>

<style scoped>
.date-pair {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px;
  max-width: 560px;
}

.date-pair m3e-form-field {
  width: 100%;
  min-width: 0;
}
</style>
