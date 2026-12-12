<script setup lang="ts">
import { computed, onMounted } from "vue";

import AppFeedback from "@/components/AppFeedback.vue";
import AppSidebar from "@/components/AppSidebar.vue";
import AppTitlebar from "@/components/AppTitlebar.vue";
import OnboardingModal from "@/components/OnboardingModal.vue";
import TaskDock from "@/components/TaskDock.vue";
import { useTheme } from "@/composables/useTheme";
import { scheduleUpdateCheck } from "@/services/updater";
import { useSettingsStore } from "@/stores/settings";
import { useTaskStore } from "@/stores/task";
import { useUiStore } from "@/stores/ui";

import Ao3View from "@/views/Ao3View.vue";
import AuthorImageView from "@/views/AuthorImageView.vue";
import AuthorTextView from "@/views/AuthorTextView.vue";
import CollectionView from "@/views/CollectionView.vue";
import HistoryView from "@/views/HistoryView.vue";
import LstView from "@/views/LstView.vue";
import SettingsView from "@/views/SettingsView.vue";
import SingleView from "@/views/SingleView.vue";

const { m3eTheme } = useTheme();
const ui = useUiStore();
const task = useTaskStore();
const settings = useSettingsStore();

const VIEWS = {
  lst: LstView,
  "author-img": AuthorImageView,
  "author-txt": AuthorTextView,
  collection: CollectionView,
  single: SingleView,
  ao3: Ao3View,
  history: HistoryView,
  settings: SettingsView,
} as const;

const currentView = computed(() => VIEWS[ui.currentView]);

onMounted(() => {
  void task.syncFromBackend();
  void settings.loadAll();
  if (!localStorage.getItem("loarchive_onboarding_done")) {
    ui.onboardingVisible = true;
  }
  scheduleUpdateCheck();
});
</script>

<template>
  <m3e-theme
    :color="m3eTheme.color"
    :scheme="m3eTheme.scheme"
    :variant="m3eTheme.variant"
    :contrast="m3eTheme.contrast"
    :motion="m3eTheme.motion"
  >
    <div class="app-shell">
      <AppTitlebar />
      <div class="app-body">
        <AppSidebar />
        <main class="app-main">
          <component :is="currentView" />
        </main>
      </div>
      <TaskDock />
      <OnboardingModal :show="ui.onboardingVisible" @done="ui.onboardingVisible = false" />
      <AppFeedback />
    </div>
  </m3e-theme>
</template>
