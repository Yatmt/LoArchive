<script setup lang="ts">
/** 页面标题区：遵循 MD3 Expressive 层次与容器圆角规范。 */

defineProps<{
  icon: string;
  title: string;
  subtitle?: string;
}>();
</script>

<template>
  <header class="page-header">
    <div class="page-header-badge" aria-hidden="true">
      <m3e-icon :name="icon" filled></m3e-icon>
    </div>
    <div class="page-header-copy">
      <m3e-heading variant="headline" size="small" level="2" emphasized>{{ title }}</m3e-heading>
      <p v-if="subtitle" class="page-header-sub">{{ subtitle }}</p>
    </div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 4px;
}

.page-header-badge {
  width: 48px;
  height: 48px;
  border-radius: var(--md-sys-shape-corner-large, 16px);
  background: var(--md-sys-color-primary-container);
  color: var(--md-sys-color-on-primary-container);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.page-header-badge m3e-icon {
  font-size: 26px;
}

.page-header-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.page-header-sub {
  margin: 0;
  color: var(--md-sys-color-on-surface-variant);
  font-size: 13.5px;
  line-height: 1.45;
}
</style>
