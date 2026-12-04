<script setup lang="ts" generic="T extends XpCardDeckItem">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import MagicCard from "./MagicCard.vue";
import type { XpCardDeckItem } from "./types";

const props = defineProps<{
  items: ReadonlyArray<T>;
  reduced?: boolean;
  maxCards?: number;
  label?: string;
}>();

defineSlots<{
  card(props: { item: T; index: number; isFront: boolean }): unknown;
}>();

const emit = defineEmits<{
  (event: "flip", cardKey: string, isFront: boolean): void;
}>();

const root = ref<HTMLElement>();
const open = ref(false);
const frontState = ref<Record<string, boolean>>({});
let observer: IntersectionObserver | undefined;
let media: MediaQueryList | undefined;

const reduced = computed(() => props.reduced ?? false);
const maxCards = computed(() => props.maxCards ?? 6);
const many = computed(() => props.items.length > maxCards.value);
const center = computed(() => (props.items.length - 1) / 2);

function slotStyle(index: number): Record<string, string | number> {
  const offset = index - center.value;
  if (reduced.value || many.value) {
    return { zIndex: index + 1 };
  }
  return {
    "--xp-deck-offset": offset,
    "--xp-deck-shift": `${offset * (open.value ? 14 : 3)}px`,
    "--xp-deck-rotate": `${offset * (open.value ? 2.2 : 8)}deg`,
    "--xp-deck-delay": `${index * 55}ms`,
    zIndex: open.value ? index + 1 : Math.max(1, props.items.length - Math.round(Math.abs(offset))),
  };
}

function onFlip(cardKey: string, isFront: boolean) {
  frontState.value = { ...frontState.value, [cardKey]: isFront };
  emit("flip", cardKey, isFront);
}

function motionChanged() {
  if (media?.matches || reduced.value) open.value = true;
}

watch(() => props.reduced, motionChanged);
watch(() => props.items, () => { frontState.value = {}; }, { deep: false });

onMounted(() => {
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (media.matches || reduced.value) {
    open.value = true;
    return;
  }
  media.addEventListener("change", motionChanged);
  observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      open.value = true;
      observer?.disconnect();
    },
    { threshold: 0.16, rootMargin: "0px 0px -6% 0px" },
  );
  if (root.value) observer.observe(root.value);
});

onBeforeUnmount(() => {
  observer?.disconnect();
  media?.removeEventListener("change", motionChanged);
});
</script>

<template>
  <section
    ref="root"
    class="xp-deck"
    :class="{
      'xp-deck--many': many,
      'xp-deck--open': open,
      'xp-deck--static': reduced,
    }"
    :aria-label="label ?? '功能卡片组'"
  >
    <div class="xp-deck-track">
      <div
        v-for="(item, index) in items"
        :key="item.cardKey"
        class="xp-deck-slot"
        :style="slotStyle(index)"
      >
        <MagicCard
          :card-key="item.cardKey"
          :title="item.title"
          :reduced="reduced"
          :front-controlled="true"
          :is-front="frontState[item.cardKey] ?? true"
          @flip="onFlip"
        >
          <template #front>
            <slot name="card" :item="item" :index="index" :is-front="true" />
          </template>
          <template #back>
            <slot name="card" :item="item" :index="index" :is-front="false" />
          </template>
        </MagicCard>
      </div>
    </div>
  </section>
</template>