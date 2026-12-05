<script setup lang="ts">
import { computed, ref } from "vue";
import { useHoverTilt } from "../../composables/useHoverTilt";

const props = withDefaults(defineProps<{
  cardKey: string;
  title: string;
  flippable?: boolean;
  frontLabel?: string;
  backLabel?: string;
  reduced?: boolean;
  isFront?: boolean;
  frontControlled?: boolean;
}>(), {
  flippable: true,
  frontLabel: "翻到背面",
  backLabel: "返回正面",
  reduced: false,
  frontControlled: false,
});

const emit = defineEmits<{
  (event: "flip", cardKey: string, isFront: boolean): void;
}>();

const root = ref<HTMLElement>();
const innerFront = ref(true);
const flippable = computed(() => props.flippable);
const reduced = computed(() => props.reduced);
const frontLabel = computed(() => props.frontLabel);
const backLabel = computed(() => props.backLabel);
const controlled = computed(() => props.frontControlled);
const front = computed(() => controlled.value ? props.isFront === true : innerFront.value);
const { tiltX, tiltY, onPointerMove, reset } = useHoverTilt({ reduced });

const innerStyle = computed(() => ({
  transform: `rotateX(${reduced.value ? 0 : tiltX.value}deg) rotateY(${front.value ? 0 : 180}deg)`,
}));

const toggleLabel = computed(() =>
  front.value ? `${frontLabel.value}：${props.title}` : `${backLabel.value}：${props.title}`,
);

function toggle() {
  const next = !front.value;
  if (!controlled.value) innerFront.value = next;
  emit("flip", props.cardKey, next);
}

function close() {
  if (front.value) return;
  if (!controlled.value) innerFront.value = true;
  emit("flip", props.cardKey, true);
}

function tilt(event: PointerEvent) {
  if (!root.value) return;
  onPointerMove(event, root.value);
}
</script>

<template>
  <article
    ref="root"
    class="xp-card3d"
    :class="{ 'is-back': !front, 'is-static': reduced }"
    @pointermove="tilt"
    @pointerleave="reset"
  >
    <div class="xp-card3d-inner" :style="innerStyle">
      <div class="xp-card-face xp-card3d-front" :inert="!front" :aria-hidden="!front">
        <slot name="front" />
      </div>
      <div class="xp-card-face xp-card3d-back" :inert="front" :aria-hidden="front">
        <slot name="back" />
      </div>
    </div>
    <button
      v-if="flippable"
      type="button"
      class="xp-card3d-toggle"
      :aria-pressed="!front"
      :aria-label="toggleLabel"
      @click="toggle"
      @keydown.esc="close"
    >
      <span class="xp-card3d-toggle-glyph" aria-hidden="true">↻</span>
      <span class="xp-card3d-toggle-label">{{ front ? frontLabel : backLabel }}</span>
    </button>
  </article>
</template>