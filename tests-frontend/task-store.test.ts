import { describe, expect, it, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";

import { useSettingsStore } from "@/stores/settings";
import { useTaskStore } from "@/stores/task";
import { notifyError, notifySuccess } from "@/services/feedback";

// mock API 层
vi.mock("@/api", () => ({
  startTask: vi.fn().mockResolvedValue({ message: "任务已启动" }),
  stopTask: vi.fn().mockResolvedValue({ message: "已请求停止任务" }),
  getTaskStatus: vi.fn().mockResolvedValue({
    running: false,
    current_task: null,
    progress: 100,
    message: "",
    logs: [],
    error: null,
  }),
  getConfig: vi.fn().mockResolvedValue({
    login_key: "LOFTER-PHONE-LOGIN-AUTH",
    login_auth: "",
    has_auth: false,
    file_path: "./dir",
  }),
  getSettings: vi.fn().mockResolvedValue({
    save_path: "./dir",
    auto_dedup: true,
    notify_on_complete: true,
  }),
  taskEventsUrl: vi.fn().mockReturnValue("http://127.0.0.1:5000/api/task/events"),
}));

vi.mock("@/services/feedback", () => ({
  notifySuccess: vi.fn(),
  notifyError: vi.fn(),
  notifyInfo: vi.fn(),
  confirmDanger: vi.fn(),
}));

describe("task store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
    ((window as any).EventSource.instances as unknown[]).length = 0;
  });

  it("start 后进入运行中状态并展开任务坞", async () => {
    const store = useTaskStore();
    await store.start("ao3", { urls: ["https://example.com"] });

    expect(store.running).toBe(true);
    expect(store.currentTaskLabel).toBe("AO3 下载");
    expect(store.dockExpanded).toBe(true);
    expect(store.progress).toBe(0);
  });

  it("applyStatus 应用后端状态", () => {
    const store = useTaskStore();
    store.$patch({
      logs: [],
    });
    store.applyStatus({
      running: true,
      current_task: "like_share_tag",
      progress: 42,
      message: "抓取中",
      logs: ["[10:00:00] 开始"],
      error: null,
    });

    expect(store.running).toBe(true);
    expect(store.currentTaskLabel).toBe("喜欢 / 推荐 / Tag 爬取");
    expect(store.progress).toBe(42);
    expect(store.logs).toEqual(["[10:00:00] 开始"]);
  });

  it("日志超过 200 行时保留最新 200 行", () => {
    const store = useTaskStore();
    for (let i = 0; i < 250; i++) {
      store.applyLogLine(`[10:00:00] line ${i}`, `line ${i}`);
    }
    expect(store.logs).toHaveLength(200);
    expect(store.logs[0]).toContain("line 50");
    expect(store.logs[199]).toContain("line 249");
  });

  it("未知任务类型回退显示原始名称", () => {
    const store = useTaskStore();
    store.applyStatus({
      running: true,
      current_task: "mystery_task",
      progress: 0,
      message: "",
      logs: [],
      error: null,
    });
    expect(store.currentTaskLabel).toBe("mystery_task");
  });

  it("任务完成后关闭 SSE 连接且仅触发一次通知", async () => {
    const store = useTaskStore();
    await store.start("ao3", { urls: ["https://example.com"] });

    const es = (window as any).EventSource.instances.at(-1);
    const donePayload = {
      running: false,
      current_task: "ao3",
      progress: 100,
      message: "完成",
      logs: [],
      error: null,
    };
    es.emit("snapshot", donePayload);
    es.emit("done", donePayload);

    expect(es.readyState).toBe(2);
    expect(notifySuccess).toHaveBeenCalledTimes(1);
  });

  it("关闭完成通知开关时不弹出完成提示", async () => {
    const settings = useSettingsStore();
    settings.settings.notify_on_complete = false;

    const store = useTaskStore();
    await store.start("ao3", { urls: ["https://example.com"] });
    const es = (window as any).EventSource.instances.at(-1);
    es.emit("done", {
      running: false,
      current_task: "ao3",
      progress: 100,
      message: "完成",
      logs: [],
      error: null,
    });

    expect(notifySuccess).not.toHaveBeenCalled();
  });

  it("任务中途出错且进度未达 100 时仍触发失败通知", async () => {
    const store = useTaskStore();
    await store.start("ao3", { urls: ["https://example.com"] });
    const es = (window as any).EventSource.instances.at(-1);
    es.emit("done", {
      running: false,
      current_task: "ao3",
      progress: 35,
      message: "失败",
      logs: [],
      error: "网络超时",
    });

    expect(notifyError).toHaveBeenCalledWith("任务失败: 网络超时");
    expect(es.readyState).toBe(2);
  });

  it("syncFromBackend 遇到已完成的旧任务时不误弹完成提示", async () => {
    const store = useTaskStore();
    await store.syncFromBackend();

    expect(store.running).toBe(false);
    expect(notifySuccess).not.toHaveBeenCalled();
  });
});
