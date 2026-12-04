<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";

const props = withDefaults(
  defineProps<{
    state: "loading" | "error" | "empty" | "unauth";
    title?: string;
    description?: string;
    actionLabel?: string;
    actionTo?: string;
    icon?: string;
  }>(),
  {
    title: "",
    description: "",
    actionLabel: "",
    actionTo: "",
    icon: "",
  },
);

defineEmits<{
  (event: "retry"): void;
}>();

const fallbackIcon = computed(() => {
  if (props.icon) return props.icon;
  if (props.state === "error") return "warning";
  if (props.state === "unauth") return "lock";
  if (props.state === "empty") return "info";
  return "clock";
});

const defaultTitle = computed(() => {
  if (props.state === "error") return "暂时无法读取";
  if (props.state === "unauth") return "需要你的独立参与入口";
  if (props.state === "empty") return "这里暂时没有内容";
  return "";
});
</script>

<template>
  <div v-if="state === 'loading'" class="xp-page-state xp-page-state--loading" role="status" aria-live="polite">
    <span class="xp-kicker">READING</span>
    <p class="xp-lede xp-mt-16">{{ description || "正在读取…" }}</p>
  </div>
  <div v-else class="xp-page-state">
    <div class="xp-empty">
      <div class="xp-empty-icon"><AppIcon :name="fallbackIcon" :size="22" /></div>
      <h3>{{ title || defaultTitle }}</h3>
      <p v-if="description">{{ description }}</p>
      <div v-if="state === 'error' || actionTo || $slots.default" class="xp-actions xp-state-actions">
        <button v-if="state === 'error'" type="button" class="xp-btn" @click="$emit('retry')">
          {{ actionLabel || "重试" }}
        </button>
        <router-link v-else-if="actionTo" :to="actionTo" class="xp-btn">{{ actionLabel }}</router-link>
        <slot />
      </div>
    </div>
  </div>
</template>