<script setup lang="ts">
import AppIcon from "./AppIcon.vue";

withDefaults(
  defineProps<{
    text?: string;
    icon?: string;
  }>(),
  {
    text: "仅本人可见",
    icon: "lock",
  },
);
</script>

<template>
  <span class="xp-private-badge">
    <AppIcon :name="icon" :size="12" />
    {{ text }}
  </span>
</template>