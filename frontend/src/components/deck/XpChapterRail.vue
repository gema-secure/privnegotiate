<script setup lang="ts">
defineProps<{
  chapters: ReadonlyArray<{ id: string; label: string }>;
  activeId: string;
}>();

const emit = defineEmits<{
  (event: "jump", id: string): void;
}>();
</script>

<template>
  <nav class="xp-chapter-rail" aria-label="页面章节导航">
    <button
      v-for="(chapter, index) in chapters"
      :key="chapter.id"
      type="button"
      class="xp-chapter-node"
      :class="{ 'is-active': chapter.id === activeId }"
      :aria-current="chapter.id === activeId ? 'true' : undefined"
      @click="emit('jump', chapter.id)"
    >
      <span class="xp-chapter-index" aria-hidden="true">{{ String(index + 1).padStart(2, "0") }}</span>
      <span class="xp-chapter-dot" aria-hidden="true" />
      <span class="xp-chapter-label">{{ chapter.label }}</span>
    </button>
  </nav>
</template>