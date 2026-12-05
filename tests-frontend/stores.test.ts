import { describe, expect, it, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";

import { useUiStore } from "@/stores/ui";
import { M3E_THEMES, THEME_SEED_COLOR } from "@/themes";

vi.mock("@/api", () => ({
  queryHistory: vi.fn(async (options: any) => ({
    items: [],
    total: 0,
    page: options?.page ?? 1,
    per_page: options?.perPage ?? 20,
    total_pages: 1,
    stats: { total: 0, images: 0, articles: 0 },
  })),
  deleteHistoryItem: vi.fn(async () => ({ message: "记录已删除" })),
  clearHistory: vi.fn(async () => ({ message: "历史记录已清空" })),
}));

describe("ui store & MD3E theme", () => {
  it("切换视图", () => {
    setActivePinia(createPinia());
    const ui = useUiStore();
    expect(ui.currentView).toBe("lst");
    ui.switchView("ao3");
    expect(ui.currentView).toBe("ao3");
  });

  it("主题配置遵循 MD3E 规范并使用 #00AEC9 种子色", () => {
    expect(THEME_SEED_COLOR).toBe("#00AEC9");
    expect(M3E_THEMES.light).toMatchObject({ color: "#00AEC9", scheme: "light", motion: "expressive" });
    expect(M3E_THEMES.dark).toMatchObject({ color: "#00AEC9", scheme: "dark", motion: "expressive" });
    expect(M3E_THEMES.bw).toMatchObject({ color: "#00AEC9", variant: "monochrome", contrast: "high" });
  });
});

describe("history store", () => {
  it("fetchPage 组合过滤参数并写回分页", async () => {
    setActivePinia(createPinia());
    const { queryHistory } = await import("@/api");
    const { useHistoryStore } = await import("@/stores/history");

    const store = useHistoryStore();
    store.search = "魔法少女";
    store.filterType = "image";
    await store.fetchPage(2);

    expect(queryHistory).toHaveBeenCalledWith(
      expect.objectContaining({ page: 2, search: "魔法少女", type: "image" }),
    );
    expect(store.page).toBe(2);
  });

  it("removeItem 与 clearAll 调用对应 API 并刷新列表", async () => {
    setActivePinia(createPinia());
    const { deleteHistoryItem, clearHistory } = await import("@/api");
    const { useHistoryStore } = await import("@/stores/history");

    const store = useHistoryStore();
    await store.removeItem("abc");
    await store.clearAll();

    expect(deleteHistoryItem).toHaveBeenCalledWith("abc");
    expect(clearHistory).toHaveBeenCalled();
  });

  it("并发查询乱序返回时丢弃旧响应", async () => {
    setActivePinia(createPinia());
    const api = await import("@/api");
    const { useHistoryStore } = await import("@/stores/history");

    let resolveFirst!: (val: any) => void;
    let resolveSecond!: (val: any) => void;
    vi.mocked(api.queryHistory)
      .mockImplementationOnce(() => new Promise((r) => (resolveFirst = r)))
      .mockImplementationOnce(() => new Promise((r) => (resolveSecond = r)));

    const store = useHistoryStore();
    const p1 = store.fetchPage(1);
    const p2 = store.fetchPage(2);

    resolveSecond({
      items: [],
      total: 40,
      page: 2,
      per_page: 20,
      total_pages: 2,
      stats: { total: 40, images: 20, articles: 20 },
    });
    await p2;

    resolveFirst({
      items: [],
      total: 10,
      page: 1,
      per_page: 20,
      total_pages: 1,
      stats: { total: 10, images: 5, articles: 5 },
    });
    await p1;

    expect(store.page).toBe(2);
    expect(store.result.total).toBe(40);
  });
});
