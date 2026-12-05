<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

const progress = ref(0);
let frame = 0;

function update() {
  frame = 0;
  const doc = document.documentElement;
  const max = doc.scrollHeight - window.innerHeight;
  progress.value = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
}

function onScroll() {
  if (frame) return;
  frame = requestAnimationFrame(update);
}

onMounted(() => {
  update();
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(frame);
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onScroll);
});
</script>

<template>
  <div
    class="scroll-progress"
    role="presentation"
    :style="{ width: `${(progress * 100).toFixed(2)}%` }"
  />
</template>