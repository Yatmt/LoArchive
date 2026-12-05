/** 全局反馈服务：基于 @m3e/web Snackbar 与 Dialog，无需组件上下文即可调用。 */

import { M3eSnackbar } from "@m3e/web/snackbar";
import { reactive } from "vue";

export interface ConfirmDialogState {
  open: boolean;
  title: string;
  content: string;
  positiveText: string;
  negativeText: string;
  danger: boolean;
  loading: boolean;
  onConfirm: (() => void | Promise<void>) | null;
}

export interface UpdateDialogState {
  open: boolean;
  latest: string;
  current: string;
  releaseUrl: string;
  onSkip: (() => void) | null;
  onDownload: (() => void) | null;
}

export const confirmState = reactive<ConfirmDialogState>({
  open: false,
  title: "",
  content: "",
  positiveText: "确认",
  negativeText: "取消",
  danger: true,
  loading: false,
  onConfirm: null,
});

export const updateDialogState = reactive<UpdateDialogState>({
  open: false,
  latest: "",
  current: "",
  releaseUrl: "",
  onSkip: null,
  onDownload: null,
});

function openSnackbar(text: string, duration = 3500) {
  if (typeof document === "undefined") return;
  try {
    M3eSnackbar.open(text, { duration, closeLabel: "关闭" });
  } catch {
    // 测试环境（jsdom）未完整实现 popover API 时静默降级
  }
}

export function notifySuccess(text: string) {
  openSnackbar(text, 3200);
}

export function notifyError(text: string) {
  openSnackbar(text, 4800);
}

export function notifyInfo(text: string) {
  openSnackbar(text, 3500);
}

/** 危险操作确认对话框 */
export function confirmDanger(options: {
  title: string;
  content: string;
  positiveText?: string;
  onConfirm: () => void | Promise<void>;
}) {
  confirmState.title = options.title;
  confirmState.content = options.content;
  confirmState.positiveText = options.positiveText ?? "确认";
  confirmState.negativeText = "取消";
  confirmState.danger = true;
  confirmState.loading = false;
  confirmState.onConfirm = options.onConfirm;
  confirmState.open = true;
}

/** 发现新版本提示对话框 */
export function showUpdateDialog(options: {
  latest: string;
  current: string;
  releaseUrl: string;
  onSkip: () => void;
  onDownload: () => void;
}) {
  updateDialogState.latest = options.latest;
  updateDialogState.current = options.current;
  updateDialogState.releaseUrl = options.releaseUrl;
  updateDialogState.onSkip = options.onSkip;
  updateDialogState.onDownload = options.onDownload;
  updateDialogState.open = true;
}
