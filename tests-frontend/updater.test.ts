import { beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "@/api";
import { ApiError } from "@/api/client";
import { notifyError, showUpdateDialog } from "@/services/feedback";
import { checkForUpdates, compareVersions } from "@/services/updater";

vi.mock("@/api", () => ({
  getVersion: vi.fn().mockResolvedValue({ version: "2.1.0" }),
  checkUpdate: vi.fn(),
}));

vi.mock("@/services/feedback", () => ({
  notifySuccess: vi.fn(),
  notifyError: vi.fn(),
  showUpdateDialog: vi.fn(),
}));

describe("compareVersions", () => {
  it("主版本号比较", () => {
    expect(compareVersions("2.0.0", "1.9.9")).toBe(1);
    expect(compareVersions("1.0.0", "2.0.0")).toBe(-1);
  });

  it("次版本号与补丁号比较", () => {
    expect(compareVersions("1.2.1", "1.2.0")).toBe(1);
    expect(compareVersions("1.2.3", "1.2.10")).toBe(-1);
  });

  it("忽略 v 前缀", () => {
    expect(compareVersions("v1.2.0", "1.2.0")).toBe(0);
  });

  it("预发布版本按数字段比较", () => {
    // dev 后缀拆成 0 参与，同版本号时 dev < 正式版
    expect(compareVersions("1.2.0-dev.1", "1.2.0")).toBe(-1);
    expect(compareVersions("1.2.1-dev.1", "1.2.0")).toBe(1);
  });

  it("段数不同时按缺失段补零", () => {
    expect(compareVersions("1.2", "1.2.0")).toBe(0);
    expect(compareVersions("1.3", "1.2.9")).toBe(1);
  });
});

describe("checkForUpdates", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("自动检查跳过已忽略版本，手动检查仍显示更新提示", async () => {
    localStorage.setItem("loarchive_update_skip", "2.2.0");
    vi.mocked(api.checkUpdate).mockResolvedValue({
      current: "2.1.0",
      latest: "2.2.0",
      release_url: "https://github.com/Yatmt/LoArchive/releases/tag/v2.2.0",
      source: "github-redirect",
    });

    await checkForUpdates(false);
    expect(showUpdateDialog).not.toHaveBeenCalled();

    await checkForUpdates(true);
    expect(showUpdateDialog).toHaveBeenCalledWith(
      expect.objectContaining({ latest: "2.2.0", current: "2.1.0" }),
    );
  });

  it("后端 404 时回退前端直连 GitHub API", async () => {
    vi.mocked(api.checkUpdate).mockRejectedValue(new ApiError(404, "接口不存在"));
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          tag_name: "v2.3.1",
          html_url: "https://github.com/Yatmt/LoArchive/releases/tag/v2.3.1",
        }),
      }),
    );

    await checkForUpdates(true);
    expect(showUpdateDialog).toHaveBeenCalledWith(
      expect.objectContaining({ latest: "2.3.1", current: "2.1.0" }),
    );
  });

  it("后端返回 502 时直接提示具体错误原因", async () => {
    vi.mocked(api.checkUpdate).mockRejectedValue(new ApiError(502, "无法获取最新版本（连接 GitHub 超时）"));

    await checkForUpdates(true);
    expect(notifyError).toHaveBeenCalledWith("检查更新失败：无法获取最新版本（连接 GitHub 超时）");
  });
});
