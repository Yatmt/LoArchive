<script setup lang="ts">
/** 应用 Logo：与主图标呼应的精装书本 + 归档书签线性 SVG。 */
withDefaults(defineProps<{ size?: number }>(), { size: 24 });
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path d="M5 19.5A2.5 2.5 0 0 1 7.5 17H19" />
    <path d="M7.5 3H19a1 1 0 0 1 1 1v17a1 1 0 0 1-1 1H7.5A2.5 2.5 0 0 1 5 19.5v-14A2.5 2.5 0 0 1 7.5 3z" />
    <path d="M13.5 3v8l2-1.5 2 1.5V3" />
    <line x1="8.5" y1="9.5" x2="11" y2="9.5" />
    <line x1="8.5" y1="13" x2="13.5" y2="13" />
  </svg>
</template>
