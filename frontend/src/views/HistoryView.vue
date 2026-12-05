<script setup lang="ts">
import type { PageEventDetail } from "@m3e/web/paginator";
import { onMounted, onUnmounted, ref, watch } from "vue";

import PageHeader from "@/components/PageHeader.vue";
import { confirmDanger, notifyError, notifySuccess } from "@/services/feedback";
import { useHistoryStore } from "@/stores/history";

const history = useHistoryStore();

const searchInput = ref(history.search);
let searchTimer: ReturnType<typeof setTimeout> | null = null;

const typeOptions = [
  { label: "全部类型", value: "" },
  { label: "图片", value: "image" },
  { label: "文章", value: "article" },
  { label: "AO3", value: "ao3" },
];

const sourceOptions = [
  { label: "全部来源", value: "" },
  { label: "Lofter", value: "lofter" },
  { label: "AO3", value: "ao3" },
];

// 防抖搜索：输入停顿 400ms 后自动查询
watch(searchInput, (value) => {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    history.search = value;
    void history.fetchPage(1);
  }, 400);
});

watch([() => history.filterType, () => history.filterSource], () => {
  void history.fetchPage(1);
});

onMounted(() => {
  void history.fetchPage();
});

onUnmounted(() => {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
});

function onTypeChange(e: Event) {
  const val = (e.target as HTMLSelectElement).value ?? "";
  history.filterType = val;
}

function onSourceChange(e: Event) {
  const val = (e.target as HTMLSelectElement).value ?? "";
  history.filterSource = val;
}

function onPageChange(e: Event) {
  const detail = (e as CustomEvent<PageEventDetail>).detail;
  if (!detail) return;
  void history.fetchPage(detail.pageIndex + 1);
}

function clearSearch() {
  searchInput.value = "";
}

function typeLabel(type: string): string {
  if (type === "image") return "图片";
  if (type === "ao3") return "AO3";
  return "文章";
}

function typeIcon(type: string): string {
  if (type === "image") return "image";
  if (type === "ao3") return "auto_stories";
  return "edit_note";
}

async function copyPath(path: string) {
  try {
    await navigator.clipboard.writeText(path);
    notifySuccess("路径已复制到剪贴板");
  } catch {
    notifyError("复制失败，请手动复制");
  }
}

function removeItem(id: string, title: string) {
  confirmDanger({
    title: "删除记录",
    content: `确定删除「${title}」这条下载记录吗？（不会删除已保存的文件）`,
    positiveText: "删除",
    onConfirm: async () => {
      try {
        await history.removeItem(id);
        notifySuccess("记录已删除");
      } catch (e) {
        notifyError(e instanceof Error ? e.message : String(e));
      }
    },
  });
}

function clearAll() {
  confirmDanger({
    title: "清空下载历史",
    content: "确定清空全部下载历史吗？此操作不可恢复（不会删除已保存的文件）。",
    positiveText: "全部清空",
    onConfirm: async () => {
      try {
        await history.clearAll();
        notifySuccess("历史记录已清空");
      } catch (e) {
        notifyError(e instanceof Error ? e.message : String(e));
      }
    },
  });
}
</script>

<template>
  <div class="panel-stack wide">
    <PageHeader icon="history" title="下载历史" subtitle="查看与管理已下载的内容记录" />

    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body toolbar-card">
        <div class="toolbar-row">
          <m3e-form-field variant="outlined" hide-subscript="always" class="toolbar-search">
            <label slot="label" for="history-search">搜索标题、作者或链接</label>
            <m3e-icon slot="prefix" name="search"></m3e-icon>
            <input id="history-search" v-model="searchInput" type="search" placeholder="输入关键词..." />
            <m3e-icon-button
              v-if="searchInput"
              slot="suffix"
              aria-label="清空搜索"
              @click="clearSearch"
            >
              <m3e-icon name="close"></m3e-icon>
            </m3e-icon-button>
          </m3e-form-field>

          <m3e-form-field variant="outlined" hide-subscript="always" class="toolbar-select">
            <label slot="label" for="history-type">类型</label>
            <m3e-select id="history-type" :value="history.filterType" @change="onTypeChange">
              <m3e-option
                v-for="opt in typeOptions"
                :key="opt.value"
                :value="opt.value"
                :selected="history.filterType === opt.value"
              >
                {{ opt.label }}
              </m3e-option>
            </m3e-select>
          </m3e-form-field>

          <m3e-form-field variant="outlined" hide-subscript="always" class="toolbar-select">
            <label slot="label" for="history-source">来源</label>
            <m3e-select id="history-source" :value="history.filterSource" @change="onSourceChange">
              <m3e-option
                v-for="opt in sourceOptions"
                :key="opt.value"
                :value="opt.value"
                :selected="history.filterSource === opt.value"
              >
                {{ opt.label }}
              </m3e-option>
            </m3e-select>
          </m3e-form-field>

          <m3e-button variant="tonal" class="m3e-danger-btn" @click="clearAll">
            <m3e-icon slot="icon" name="delete_sweep"></m3e-icon>
            清空
          </m3e-button>
        </div>

        <m3e-chip-set class="stats-chips" aria-live="polite">
          <m3e-chip>
            <m3e-icon slot="icon" name="inventory_2"></m3e-icon>
            共 {{ history.result.stats.total }} 条
          </m3e-chip>
          <m3e-chip>
            <m3e-icon slot="icon" name="image"></m3e-icon>
            图片 {{ history.result.stats.images }}
          </m3e-chip>
          <m3e-chip>
            <m3e-icon slot="icon" name="article"></m3e-icon>
            文章 {{ history.result.stats.articles }}
          </m3e-chip>
        </m3e-chip-set>
      </div>
    </m3e-card>

    <m3e-card variant="outlined" class="m3e-section-card list-card">
      <div class="card-body">
        <div v-if="history.loading" class="list-state">
          <m3e-loading-indicator variant="contained"></m3e-loading-indicator>
          <span>正在加载下载记录...</span>
        </div>

        <div v-else-if="history.result.items.length === 0" class="list-state">
          <m3e-icon
            :name="history.loadError ? 'cloud_off' : 'inbox'"
            class="empty-icon"
          ></m3e-icon>
          <span>{{ history.loadError || "暂无下载记录，去下载一些内容吧" }}</span>
          <m3e-button v-if="history.loadError" variant="tonal" @click="history.fetchPage()">
            <m3e-icon slot="icon" name="refresh"></m3e-icon>
            重试
          </m3e-button>
        </div>

        <template v-else>
          <m3e-list variant="segmented" class="history-list">
            <m3e-list-item v-for="item in history.result.items" :key="item.id">
              <div slot="leading" class="item-avatar" aria-hidden="true">
                <m3e-icon :name="typeIcon(item.type)" filled></m3e-icon>
              </div>
              <span class="item-title" :title="item.url">{{ item.title }}</span>
              <span slot="supporting-text" class="item-meta">
                <span class="type-pill">{{ typeLabel(item.type) }}</span>
                <span>{{ item.author }}</span>
                <span>·</span>
                <span>{{ item.download_time }}</span>
              </span>
              <div slot="trailing" class="item-actions">
                <m3e-icon-button
                  :title="'复制路径: ' + item.file_path"
                  aria-label="复制路径"
                  @click="copyPath(item.file_path)"
                >
                  <m3e-icon name="content_copy"></m3e-icon>
                </m3e-icon-button>
                <m3e-icon-button
                  class="m3e-danger-btn"
                  :aria-label="`删除 ${item.title}`"
                  title="删除记录"
                  @click="removeItem(item.id, item.title)"
                >
                  <m3e-icon name="delete"></m3e-icon>
                </m3e-icon-button>
              </div>
            </m3e-list-item>
          </m3e-list>

          <div v-if="history.result.total > history.perPage" class="list-pagination">
            <m3e-paginator
              :length="history.result.total"
              :page-size="history.perPage"
              :page-index="history.page - 1"
              hide-page-size
              show-first-last-buttons
              first-page-label="首页"
              previous-page-label="上一页"
              next-page-label="下一页"
              last-page-label="末页"
              @page="onPageChange"
            ></m3e-paginator>
          </div>
        </template>
      </div>
    </m3e-card>
  </div>
</template>

<style scoped>
.toolbar-card {
  gap: 14px;
}

.toolbar-row {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.toolbar-search {
  flex: 1;
  min-width: 220px;
}

.toolbar-select {
  width: 148px;
}

.stats-chips {
  display: flex;
  flex-wrap: wrap;
}

.list-card {
  min-height: 300px;
}

.list-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 56px 16px;
  color: var(--md-sys-color-on-surface-variant);
  font-size: 14px;
}

.empty-icon {
  font-size: 40px;
  color: var(--md-sys-color-outline);
}

.history-list {
  max-height: 540px;
  overflow-y: auto;
}

.item-avatar {
  width: 40px;
  height: 40px;
  border-radius: var(--md-sys-shape-corner-medium, 12px);
  background: var(--md-sys-color-primary-container);
  color: var(--md-sys-color-on-primary-container);
  display: flex;
  align-items: center;
  justify-content: center;
}

.item-title {
  font-weight: 500;
  color: var(--md-sys-color-on-surface);
}

.item-meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.type-pill {
  padding: 1px 8px;
  border-radius: var(--md-sys-shape-corner-full, 999px);
  background: var(--md-sys-color-secondary-container);
  color: var(--md-sys-color-on-secondary-container);
  font-size: 11.5px;
  font-weight: 600;
}

.item-actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

.list-pagination {
  display: flex;
  justify-content: center;
  padding-top: 8px;
}
</style>
