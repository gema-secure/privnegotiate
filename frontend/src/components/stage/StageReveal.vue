<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, watch } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const selector = [
  ".xp-head",
  ".xp-panel",
  ".xp-section",
  ".xp-entry",
  ".xp-index",
  ".xp-chapters",
  ".xp-stat",
  ".xp-dish",
  ".xp-poster",
  ".xp-story",
  ".xp-timeline-item",
  ".xp-concern",
  ".xp-metric",
  ".xp-empty",
  ".xp-choice-block",
  ".xp-choice-grid",
  ".xp-concern-form",
  ".xp-concern-list",
  ".xp-nl",
  ".xp-nl-proposals",
  ".xp-alt-rows",
  ".xp-form-actions",
  ".xp-answer-summary",
  ".xp-answer-stage",
  ".xp-confirm-actions",
  ".xp-metrics",
  ".xp-review",
  ".xp-member-row",
  ".xp-view-switch",
  ".xp-history-item",
  ".xp-attr-fact",
  ".xp-decision",
  ".xp-retained",
  ".xp-removal",
  ".xp-invite",
  ".xp-deck",
  ".xp-card3d",
  ".xp-chapter-rail",
  ".xp-scenario-deck",
].join(",");

let observer: IntersectionObserver | undefined;
let mutation: MutationObserver | undefined;
let media: MediaQueryList | undefined;
let timer = 0;
let mutationTimer = 0;

function isImmersive() {
  const path = route.path;
  return path === "/experience" || path.endsWith("/me/history") || path.endsWith("/result");
}

function arm() {
  if (!observer || isImmersive() || media?.matches) return;
  document.querySelectorAll<HTMLElement>(selector).forEach((element, index) => {
    if (element.dataset.xpReveal) return;
    if (element.closest(".experience-preview") || element.closest(".shared-deck") || element.closest(".choice-orbit")) return;
    if (element.classList.contains("xp-card3d") && element.closest(".xp-deck")) return;
    const rect = element.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.9) return;
    element.dataset.xpReveal = "1";
    element.classList.add("xp-reveal-ready");
    element.style.setProperty("--xp-reveal-delay", `${Math.min(index * 28, 160)}ms`);
    observer?.observe(element);
  });
}

function schedule() {
  window.clearTimeout(timer);
  timer = window.setTimeout(arm, 80);
}

function onMutation() {
  window.clearTimeout(mutationTimer);
  mutationTimer = window.setTimeout(arm, 140);
}

watch(
  () => route.fullPath,
  async () => {
    await nextTick();
    schedule();
    window.setTimeout(schedule, 420);
  },
);

onMounted(() => {
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("xp-reveal-in");
        observer?.unobserve(entry.target);
      }
    },
    { rootMargin: "0px 0px -6% 0px", threshold: 0.05 },
  );
  mutation = new MutationObserver(onMutation);
  mutation.observe(document.body, { childList: true, subtree: true });
  schedule();
  window.setTimeout(schedule, 420);
});

onBeforeUnmount(() => {
  window.clearTimeout(timer);
  window.clearTimeout(mutationTimer);
  observer?.disconnect();
  mutation?.disconnect();
});
</script>

<template>
  <span v-if="false" />
</template>