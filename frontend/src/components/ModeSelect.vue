<script setup lang="ts">
/** 模式选择分段按钮组（基于 @m3e/web m3e-segmented-button）。 */

interface ModeOption {
  value: string;
  label: string;
  icon: string;
}

defineProps<{
  options: ModeOption[];
  /** 无障碍名 */
  label: string;
  disabled?: boolean;
}>();

const model = defineModel<string>({ required: true });

function onSelect(value: string) {
  model.value = value;
}
</script>

<template>
  <m3e-segmented-button
    class="mode-segmented"
    :aria-label="label"
    :disabled="disabled || undefined"
  >
    <m3e-button-segment
      v-for="option in options"
      :key="option.value"
      :value="option.value"
      :checked="model === option.value"
      @click="onSelect(option.value)"
    >
      <m3e-icon slot="icon" :name="option.icon" :filled="model === option.value"></m3e-icon>
      {{ option.label }}
    </m3e-button-segment>
  </m3e-segmented-button>
</template>

<style scoped>
.mode-segmented {
  display: flex;
  width: 100%;
}

.mode-segmented m3e-button-segment {
  flex: 1;
}
</style>
