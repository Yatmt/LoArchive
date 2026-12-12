/** 更新检查：优先通过本地后端检查（免 GitHub API 限流且自动继承系统代理），不可达时回退前端直连。 */

import * as api from "@/api";
import { ApiError } from "@/api/client";
import { openExternal } from "@/composables/usePlatform";
import { notifyError, notifySuccess, showUpdateDialog } from "@/services/feedback";

const RELEASES_PAGE = "https://github.com/Yatmt/LoArchive/releases/latest";
const RELEASES_API = "https://api.github.com/repos/Yatmt/LoArchive/releases/latest";
const SKIP_KEY = "loarchive_update_skip";
const FETCH_TIMEOUT_MS = 8000;

interface GithubRelease {
  tag_name?: string;
  html_url?: string;
  body?: string;
}

interface ParsedVersion {
  nums: number[];
  /** 预发布段（如 "dev.1"），正式版为 null */
  pre: string | null;
}

function parseVersion(version: string): ParsedVersion {
  const cleaned = version.replace(/^v/i, "");
  const dash = cleaned.indexOf("-");
  const core = dash === -1 ? cleaned : cleaned.slice(0, dash);
  const pre = dash === -1 ? null : cleaned.slice(dash + 1);
  return {
    nums: core.split(/[.+]/).map((part) => parseInt(part, 10) || 0),
    pre,
  };
}

/** a > b 返回 1，a < b 返回 -1，相等返回 0（SemVer 语义：预发布版 < 正式版） */
export function compareVersions(a: string, b: string): number {
  const pa = parseVersion(a);
  const pb = parseVersion(b);
  const length = Math.max(pa.nums.length, pb.nums.length);
  for (let i = 0; i < length; i++) {
    const diff = (pa.nums[i] ?? 0) - (pb.nums[i] ?? 0);
    if (diff !== 0) return diff > 0 ? 1 : -1;
  }
  // 数字段相同：正式版 > 预发布版
  if (pa.pre === null && pb.pre === null) return 0;
  if (pa.pre === null) return 1;
  if (pb.pre === null) return -1;
  // 都是预发布版：逐段比较，数字段按数值，其余按字典序
  const paParts = pa.pre.split(".");
  const pbParts = pb.pre.split(".");
  const preLength = Math.max(paParts.length, pbParts.length);
  for (let i = 0; i < preLength; i++) {
    const x = paParts[i];
    const y = pbParts[i];
    if (x === undefined) return -1;
    if (y === undefined) return 1;
    const xn = Number(x);
    const yn = Number(y);
    if (!Number.isNaN(xn) && !Number.isNaN(yn) && x !== "" && y !== "") {
      if (xn !== yn) return xn > yn ? 1 : -1;
    } else if (x !== y) {
      return x > y ? 1 : -1;
    }
  }
  return 0;
}

export async function fetchCurrentVersion(): Promise<string> {
  try {
    const { version } = await api.getVersion();
    return version;
  } catch {
    // 后端不可达时退回构建期注入的版本
    return __APP_VERSION__;
  }
}

async function fetchLatestFromBrowser(): Promise<{ latest: string; releaseUrl: string }> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
  try {
    const response = await fetch(RELEASES_API, {
      headers: { Accept: "application/vnd.github+json" },
      signal: controller.signal,
    });
    if (response.status === 403 || response.status === 429) {
      throw new Error(`GitHub API 限流 (HTTP ${response.status})`);
    }
    if (!response.ok) {
      throw new Error(`GitHub 返回 HTTP ${response.status}`);
    }
    const release = (await response.json()) as GithubRelease;
    const latest = release.tag_name?.replace(/^v/i, "") ?? "";
    if (!latest) throw new Error("未返回有效版本号");
    return {
      latest,
      releaseUrl: release.html_url ?? RELEASES_PAGE,
    };
  } finally {
    window.clearTimeout(timer);
  }
}

export async function checkForUpdates(manual: boolean) {
  let currentVersion = "";
  let latest = "";
  let targetUrl = RELEASES_PAGE;

  try {
    const backendResult = await api.checkUpdate();
    currentVersion = backendResult.current;
    latest = backendResult.latest.replace(/^v/i, "");
    targetUrl = backendResult.release_url || RELEASES_PAGE;
  } catch (backendErr) {
    // 后端不可达或旧版后端无此接口时，退回前端直连 GitHub API；若后端已明确返回 502 错误则直接反馈
    const canFallbackToBrowser =
      !(backendErr instanceof ApiError) || backendErr.status === 0 || backendErr.status === 404;

    if (!canFallbackToBrowser) {
      if (manual) {
        notifyError(`检查更新失败：${backendErr.message}`);
      }
      return;
    }

    currentVersion = await fetchCurrentVersion();
    try {
      const direct = await fetchLatestFromBrowser();
      latest = direct.latest;
      targetUrl = direct.releaseUrl;
    } catch (directErr) {
      if (manual) {
        const reason =
          directErr instanceof Error && directErr.name === "AbortError"
            ? "请求超时，请检查网络或代理设置"
            : directErr instanceof Error && directErr.message
              ? directErr.message
              : "无法访问 GitHub，请检查网络后重试";
        notifyError(`检查更新失败：${reason}`);
      }
      return;
    }
  }

  if (latest && compareVersions(latest, currentVersion) > 0) {
    // 自动检查遵循用户忽略记录；手动检查始终提示新版本
    if (!manual && localStorage.getItem(SKIP_KEY) === latest) return;
    showUpdateDialog({
      latest,
      current: currentVersion,
      releaseUrl: targetUrl,
      onSkip: () => {
        localStorage.setItem(SKIP_KEY, latest);
      },
      onDownload: () => {
        void openExternal(targetUrl);
      },
    });
  } else if (manual) {
    notifySuccess(`已是最新版本（v${currentVersion}）`);
  }
}

/** 应用启动后延迟自动检查（不弹"已最新"提示） */
export function scheduleUpdateCheck() {
  window.setTimeout(() => {
    void checkForUpdates(false);
  }, 3000);
}
