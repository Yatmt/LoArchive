/** 下载历史：分页查询、过滤搜索、删除与清空。 */

import { defineStore } from "pinia";
import { ref } from "vue";

import * as api from "@/api";
import type { HistoryQueryResult } from "@/api/types";

const EMPTY: HistoryQueryResult = {
  items: [],
  total: 0,
  page: 1,
  per_page: 20,
  total_pages: 1,
  stats: { total: 0, images: 0, articles: 0 },
};

export const useHistoryStore = defineStore("history", () => {
  const result = ref<HistoryQueryResult>(EMPTY);
  const page = ref(1);
  const perPage = ref(20);
  const filterType = ref("");
  const filterSource = ref("");
  const search = ref("");
  const loading = ref(false);
  const loadError = ref("");

  /** 递增请求序号，丢弃乱序返回的旧响应 */
  let requestSeq = 0;

  async function fetchPage(targetPage?: number) {
    const seq = ++requestSeq;
    loading.value = true;
    loadError.value = "";
    if (targetPage) page.value = targetPage;
    try {
      const data = await api.queryHistory({
        page: page.value,
        perPage: perPage.value,
        type: filterType.value,
        source: filterSource.value,
        search: search.value.trim(),
      });
      if (seq !== requestSeq) return;
      result.value = data;
      page.value = data.page;
    } catch (e) {
      if (seq !== requestSeq) return;
      loadError.value = e instanceof Error ? e.message : String(e);
    } finally {
      if (seq === requestSeq) {
        loading.value = false;
      }
    }
  }

  async function removeItem(itemId: string) {
    await api.deleteHistoryItem(itemId);
    await fetchPage();
  }

  async function clearAll() {
    await api.clearHistory();
    await fetchPage(1);
  }

  return {
    result,
    page,
    perPage,
    filterType,
    filterSource,
    search,
    loading,
    loadError,
    fetchPage,
    removeItem,
    clearAll,
  };
});
