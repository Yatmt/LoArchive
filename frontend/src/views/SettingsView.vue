<script setup lang="ts">
import { onMounted, ref } from "vue";

import PageHeader from "@/components/PageHeader.vue";
import { isTauri, pickFolder } from "@/composables/usePlatform";
import { useTheme } from "@/composables/useTheme";
import { notifyError } from "@/services/feedback";
import { checkForUpdates, fetchCurrentVersion } from "@/services/updater";
import { useSettingsStore } from "@/stores/settings";
import type { ThemeName } from "@/themes";

const settings = useSettingsStore();
const { themeName, setTheme } = useTheme();

const loginKey = ref("LOFTER-PHONE-LOGIN-AUTH");
const loginAuth = ref("");
const hasAuth = ref(false);
const maskedAuth = ref("");
const savePathInput = ref("");
const version = ref("");
const checkingUpdate = ref(false);
const savingLogin = ref(false);
const savingPath = ref(false);
const retryingBackend = ref(false);

const loginKeyOptions = [
  { label: "手机号登录", value: "LOFTER-PHONE-LOGIN-AUTH" },
  { label: "Lofter ID 登录", value: "Authorization" },
  { label: "QQ / 微信 / 微博登录", value: "LOFTER_SESS" },
  { label: "邮箱登录", value: "NTES_SESS" },
];

const themeOptions: { value: ThemeName; label: string; icon: string }[] = [
  { value: "light", label: "默认", icon: "light_mode" },
  { value: "dark", label: "深色", icon: "dark_mode" },
  { value: "bw", label: "黑白块", icon: "contrast" },
];

const helpSteps = [
  "首次使用请先在上方配置登录信息",
  "从左侧导航选择对应的爬取功能",
  "填写链接后点击开始按钮",
  "下载进度与日志显示在底部任务坞，完成后可在下载历史中查看",
  "AO3 功能无需配置登录信息",
];

async function syncSettings() {
  await settings.loadAll();
  loginKey.value = settings.config.login_key;
  hasAuth.value = settings.config.has_auth;
  maskedAuth.value = settings.config.has_auth ? settings.config.login_auth : "";
  savePathInput.value = settings.settings.save_path;
}

onMounted(async () => {
  await syncSettings();
  version.value = await fetchCurrentVersion();
});

async function onRetryBackend() {
  retryingBackend.value = true;
  try {
    await syncSettings();
  } finally {
    retryingBackend.value = false;
  }
}

function onLoginKeyChange(e: Event) {
  const val = (e.target as HTMLSelectElement).value;
  if (val) loginKey.value = val;
}

async function onSaveLogin() {
  const trimmed = loginAuth.value.trim();
  if (!trimmed) {
    notifyError(hasAuth.value ? "请输入新的完整授权码后再保存" : "请填写授权码");
    return;
  }
  savingLogin.value = true;
  try {
    await settings.saveLogin(loginKey.value, trimmed);
    hasAuth.value = settings.config.has_auth;
    maskedAuth.value = settings.config.login_auth;
    loginAuth.value = "";
  } catch (e) {
    notifyError(e instanceof Error ? e.message : String(e));
  } finally {
    savingLogin.value = false;
  }
}

async function onBrowse() {
  const picked = await pickFolder(savePathInput.value);
  if (picked) savePathInput.value = picked;
}

async function onSavePath() {
  if (!savePathInput.value.trim()) {
    notifyError("请填写保存路径");
    return;
  }
  savingPath.value = true;
  try {
    await settings.saveSettings({ save_path: savePathInput.value.trim() });
    savePathInput.value = settings.settings.save_path;
  } catch {
    // 错误已由 settings.saveSettings 弹出提示
  } finally {
    savingPath.value = false;
  }
}

async function onToggleDedup(e: Event) {
  const value = Boolean((e.target as HTMLInputElement).checked);
  try {
    await settings.saveSettings({ auto_dedup: value });
  } catch {
    // 错误已由 store 通知，保持原状态
  }
}

async function onToggleNotify(e: Event) {
  const value = Boolean((e.target as HTMLInputElement).checked);
  try {
    await settings.saveSettings({ notify_on_complete: value });
  } catch {
    // 错误已由 store 通知，保持原状态
  }
}

async function onCheckUpdate() {
  checkingUpdate.value = true;
  try {
    await checkForUpdates(true);
  } finally {
    checkingUpdate.value = false;
  }
}
</script>

<template>
  <div class="panel-stack">
    <PageHeader icon="settings" title="设置" subtitle="登录配置、存储路径与应用偏好" />

    <m3e-callout v-if="settings.backendDown" variant="error" class="offline-callout">
      <m3e-icon slot="icon" name="cloud_off"></m3e-icon>
      <span slot="label">后端服务未连接</span>
      <div class="offline-body">
        <span>无法读取或保存配置，请确认 LoArchive 后端正在运行。</span>
        <m3e-button variant="tonal" size="small" :disabled="retryingBackend || undefined" @click="onRetryBackend">
          <m3e-icon slot="icon" name="refresh"></m3e-icon>
          {{ retryingBackend ? "重试中..." : "重试连接" }}
        </m3e-button>
      </div>
    </m3e-callout>

    <!-- 登录配置 -->
    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="card-section-header">
          <m3e-icon name="key" filled></m3e-icon>
          <m3e-heading variant="title" size="medium" level="3">登录配置</m3e-heading>
          <span v-if="hasAuth" class="auth-status-pill">已配置</span>
        </div>

        <m3e-form-field variant="outlined" class="login-key-field">
          <label slot="label" for="login-key">登录方式</label>
          <m3e-select id="login-key" :value="loginKey" @change="onLoginKeyChange">
            <m3e-option
              v-for="opt in loginKeyOptions"
              :key="opt.value"
              :value="opt.value"
              :selected="loginKey === opt.value"
            >
              {{ opt.label }}
            </m3e-option>
          </m3e-select>
        </m3e-form-field>

        <m3e-form-field variant="outlined" class="full-width">
          <label slot="label" for="login-auth">授权码</label>
          <textarea
            id="login-auth"
            v-model="loginAuth"
            rows="3"
            :placeholder="hasAuth ? '输入新授权码以覆盖当前配置' : '从浏览器开发者工具获取 Cookie 值'"
            :disabled="savingLogin"
          ></textarea>
          <span slot="hint">
            <template v-if="hasAuth && maskedAuth">
              当前已保存：{{ maskedAuth }}（留空不会覆盖，避免误存脱敏值）。
            </template>
            打开 Lofter → F12 → Application → Cookies → 找到对应 Cookie 的值
          </span>
        </m3e-form-field>

        <div>
          <m3e-button variant="filled" :disabled="savingLogin || undefined" @click="onSaveLogin">
            <m3e-icon slot="icon" name="save"></m3e-icon>
            {{ savingLogin ? "保存中..." : "保存配置" }}
          </m3e-button>
        </div>
      </div>
    </m3e-card>

    <!-- 存储设置 -->
    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="card-section-header">
          <m3e-icon name="folder" filled></m3e-icon>
          <m3e-heading variant="title" size="medium" level="3">存储设置</m3e-heading>
        </div>

        <div class="path-row">
          <m3e-form-field variant="outlined" class="path-field">
            <label slot="label" for="save-path">保存路径</label>
            <input id="save-path" v-model="savePathInput" type="text" placeholder="./dir" :disabled="savingPath" />
            <span slot="hint">支持相对路径（如 ./dir）或绝对路径（如 D:\Downloads）</span>
          </m3e-form-field>

          <div class="path-actions">
            <m3e-button v-if="isTauri" variant="outlined" :disabled="savingPath || undefined" @click="onBrowse">
              <m3e-icon slot="icon" name="folder_open"></m3e-icon>
              浏览
            </m3e-button>
            <m3e-button variant="filled" :disabled="savingPath || undefined" @click="onSavePath">
              <m3e-icon slot="icon" name="save"></m3e-icon>
              {{ savingPath ? "保存中..." : "保存" }}
            </m3e-button>
          </div>
        </div>
      </div>
    </m3e-card>

    <!-- 外观与偏好 -->
    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="card-section-header">
          <m3e-icon name="palette" filled></m3e-icon>
          <m3e-heading variant="title" size="medium" level="3">外观与偏好</m3e-heading>
        </div>

        <div class="form-group">
          <span class="form-group-label">主题风格（Material 3 Expressive · #00AEC9）</span>
          <m3e-segmented-button class="theme-segmented" aria-label="主题风格">
            <m3e-button-segment
              v-for="option in themeOptions"
              :key="option.value"
              :value="option.value"
              :checked="themeName === option.value"
              @click="setTheme(option.value)"
            >
              <m3e-icon slot="icon" :name="option.icon" :filled="themeName === option.value"></m3e-icon>
              {{ option.label }}
            </m3e-button-segment>
          </m3e-segmented-button>
        </div>

        <m3e-divider></m3e-divider>

        <div class="setting-line">
          <div class="setting-copy">
            <span class="setting-label">自动去重</span>
            <span class="setting-desc">跳过已下载过的内容</span>
          </div>
          <m3e-switch
            icons="both"
            aria-label="自动去重"
            :checked="settings.settings.auto_dedup"
            @change="onToggleDedup"
          ></m3e-switch>
        </div>

        <m3e-divider></m3e-divider>

        <div class="setting-line">
          <div class="setting-copy">
            <span class="setting-label">完成通知</span>
            <span class="setting-desc">任务完成时弹出提示</span>
          </div>
          <m3e-switch
            icons="both"
            aria-label="完成通知"
            :checked="settings.settings.notify_on_complete"
            @change="onToggleNotify"
          ></m3e-switch>
        </div>
      </div>
    </m3e-card>

    <!-- 软件更新 -->
    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="card-section-header">
          <m3e-icon name="system_update" filled></m3e-icon>
          <m3e-heading variant="title" size="medium" level="3">软件更新</m3e-heading>
        </div>

        <div class="setting-line">
          <div class="setting-copy">
            <span class="setting-label">当前版本 v{{ version || "..." }}</span>
            <span class="setting-desc">应用启动时会自动检查更新，也可以随时手动检查</span>
          </div>
          <m3e-button variant="tonal" :disabled="checkingUpdate || undefined" @click="onCheckUpdate">
            <m3e-icon slot="icon" name="refresh"></m3e-icon>
            {{ checkingUpdate ? "检查中..." : "检查更新" }}
          </m3e-button>
        </div>
      </div>
    </m3e-card>

    <!-- 使用说明 -->
    <m3e-card variant="outlined" class="m3e-section-card">
      <div class="card-body">
        <div class="card-section-header">
          <m3e-icon name="menu_book" filled></m3e-icon>
          <m3e-heading variant="title" size="medium" level="3">使用说明</m3e-heading>
        </div>

        <ol class="help-list">
          <li v-for="(step, idx) in helpSteps" :key="idx">{{ step }}</li>
        </ol>
      </div>
    </m3e-card>
  </div>
</template>

<style scoped>
.offline-callout {
  display: block;
  width: 100%;
}

.offline-body {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.auth-status-pill {
  margin-left: auto;
  padding: 2px 10px;
  border-radius: var(--md-sys-shape-corner-full, 999px);
  background: var(--md-sys-color-primary-container);
  color: var(--md-sys-color-on-primary-container);
  font-size: 12px;
  font-weight: 600;
}

.login-key-field {
  max-width: 340px;
}

.path-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}

.path-field {
  flex: 1;
  min-width: 240px;
}

.path-actions {
  display: flex;
  gap: 8px;
  padding-top: 8px;
}

.theme-segmented {
  max-width: 380px;
  width: 100%;
  display: flex;
}

.theme-segmented m3e-button-segment {
  flex: 1;
}

.setting-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.setting-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.setting-label {
  font-weight: 600;
  font-size: 14px;
  color: var(--md-sys-color-on-surface);
}

.setting-desc {
  font-size: 12.5px;
  color: var(--md-sys-color-on-surface-variant);
}

.help-list {
  margin: 0;
  padding-left: 20px;
  color: var(--md-sys-color-on-surface-variant);
  font-size: 13.5px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
</style>
