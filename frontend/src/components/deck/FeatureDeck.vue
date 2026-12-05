<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import MagicCard from "./MagicCard.vue";
import { registerStage } from "../../composables/useScrollStage";

export interface FeatureEntry {
  key: string;
  index: string;
  kicker: string;
  title: string;
  summary: string;
  detail: string;
  facts: string[];
}

const props = withDefaults(defineProps<{
  features: ReadonlyArray<FeatureEntry>;
  reduced?: boolean;
  label?: string;
}>(), { reduced: false, label: "机制说明" });

const section = ref<HTMLElement>();
const progress = ref(0);
const flipped = ref<Record<string, boolean>>({});
const narrow = ref(false);
const target = ref(0);
let dispose: (() => void) | undefined;
let frame = 0;
let last = 0;
let running = false;

const count = computed(() => props.features.length);
const center = computed(() => (count.value - 1) / 2);
const reduced = computed(() => props.reduced);

/** 0 = cards stacked, 1 = fully fanned out. */
const spread = computed(() => {
  if (reduced.value || narrow.value) return 1;
  const t = Math.max(0, Math.min(1, (progress.value - 0.1) / 0.5));
  return t * t * (3 - 2 * t);
});

/** Per-card flip, staggered so cards do not all turn at once. */
function flipAmount(index: number): number {
  if (reduced.value || narrow.value) return 0;
  const start = 0.5 + index * 0.09;
  const t = Math.max(0, Math.min(1, (progress.value - start) / 0.26));
  return t * t * (3 - 2 * t);
}

/**
 * Cards start on the front (title and summary) while gathered, and turn to the
 * back (detail and facts) as the section scrolls through.
 */
function isFront(key: string, index: number): boolean {
  const override = flipped.value[key];
  if (override !== undefined) return override;
  return flipAmount(index) < 0.5;
}

function cardStyle(index: number): Record<string, string | number> {
  if (reduced.value || narrow.value) return { zIndex: index + 1 };
  const offset = index - center.value;
  const amount = spread.value;
  const flip = flipAmount(index);
  const x = offset * (26 + 262 * amount);
  const rotate = offset * (11 - 8 * amount);
  const y = Math.abs(offset) * (26 - 20 * amount) + flip * 16;
  // While gathered, only the top card stays opaque. Semi-transparent stacked
  // cards let their text show through each other and become unreadable.
  const isTop = index === count.value - 1;
  const opacity = isTop ? 1 : 0.25 + amount * 0.75;
  return {
    transform: `translate3d(calc(-50% + ${x.toFixed(2)}px), ${y.toFixed(2)}px, 0) rotate(${rotate.toFixed(2)}deg) scale(${(0.88 + amount * 0.12).toFixed(4)})`,
    opacity: opacity.toFixed(3),
    zIndex: index + 1,
  };
}

function onFlip(key: string, front: boolean) {
  flipped.value = { ...flipped.value, [key]: front };
}

function readScroll() {
  const element = section.value;
  if (!element) return;
  const distance = Math.max(1, element.offsetHeight - window.innerHeight);
  target.value = Math.max(0, Math.min(1, -element.getBoundingClientRect().top / distance));
}

function tick(time: number) {
  if (!running) return;
  frame = requestAnimationFrame(tick);
  const dt = Math.min(50, time - (last || time - 16));
  last = time;
  const next = progress.value + (target.value - progress.value) * (1 - Math.exp(-dt / 110));
  if (Math.abs(next - progress.value) > 0.0002) progress.value = next;
}

function onVisibility() {
  if (document.hidden) {
    running = false;
    cancelAnimationFrame(frame);
    return;
  }
  if (running) return;
  running = true;
  last = 0;
  frame = requestAnimationFrame(tick);
}

function readViewport() {
  narrow.value = window.innerWidth <= 760;
  readScroll();
}

onMounted(() => {
  readViewport();
  window.addEventListener("resize", readViewport, { passive: true });
  window.addEventListener("scroll", readScroll, { passive: true });
  document.addEventListener("visibilitychange", onVisibility);
  if (section.value) dispose = registerStage({ el: section.value });
  if (reduced.value || narrow.value) {
    progress.value = 1;
    return;
  }
  running = true;
  frame = requestAnimationFrame(tick);
});

onBeforeUnmount(() => {
  running = false;
  cancelAnimationFrame(frame);
  dispose?.();
  window.removeEventListener("resize", readViewport);
  window.removeEventListener("scroll", readScroll);
  document.removeEventListener("visibilitychange", onVisibility);
});
</script>

<template>
  <section
    ref="section"
    class="xp-feature-deck"
    :class="{ 'xp-feature-deck--static': reduced || narrow }"
    :aria-label="label"
  >
    <div class="xp-feature-stage">
      <header class="xp-feature-head">
        <span class="xp-kicker">HOW IT HOLDS</span>
        <h2>三条机制，撑住一次协商</h2>
        <p>继续滚动，卡片依次展开并翻面；也可以直接点击卡片右上角翻面。</p>
      </header>

      <div class="xp-feature-cards">
        <div
          v-for="(feature, index) in features"
          :key="feature.key"
          class="xp-feature-slot"
          :style="cardStyle(index)"
        >
          <MagicCard
            :card-key="feature.key"
            :title="feature.title"
            :reduced="reduced"
            :front-controlled="true"
            :is-front="isFront(feature.key, index)"
            front-label="翻面看细节"
            back-label="回到正面"
            @flip="onFlip"
          >
            <template #front>
              <div class="xp-feature-face">
                <div class="xp-feature-top">
                  <span class="xp-feature-index">{{ feature.index }}</span>
                  <span class="xp-feature-kicker">{{ feature.kicker }}</span>
                </div>
                <h3>{{ feature.title }}</h3>
                <p>{{ feature.summary }}</p>
                <span class="xp-feature-hint">↻ 翻面看细节</span>
              </div>
            </template>
            <template #back>
              <div class="xp-feature-back">
                <span class="xp-feature-back-kicker">{{ feature.index }} / {{ feature.kicker }}</span>
                <h3>{{ feature.title }}</h3>
                <p>{{ feature.detail }}</p>
                <ul class="xp-feature-facts">
                  <li v-for="fact in feature.facts" :key="fact">{{ fact }}</li>
                </ul>
              </div>
            </template>
          </MagicCard>
        </div>
      </div>

      <div class="xp-feature-progress" aria-hidden="true">
        <span :style="{ transform: `scaleX(${progress.toFixed(4)})` }" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.xp-feature-deck {
  position: relative;
  height: 230svh;
  margin-top: clamp(48px, 6vw, 76px);
  isolation: isolate;
}

.xp-feature-stage {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 100svh;
  padding: clamp(56px, 8vh, 96px) 0 clamp(38px, 5vh, 64px);
  overflow: hidden;
}

.xp-feature-head {
  text-align: center;
}

.xp-feature-head h2 {
  margin: 12px 0 0;
  color: var(--xp-ink-strong);
  font-size: clamp(26px, 3.4vw, 44px);
  font-weight: 300;
  letter-spacing: -0.03em;
  line-height: 1.25;
}

.xp-feature-head p {
  max-width: 540px;
  margin: 12px auto 0;
  color: var(--xp-muted);
  font-size: 15px;
  line-height: 1.9;
}

.xp-feature-cards {
  position: relative;
  height: clamp(300px, 34vw, 360px);
  margin-top: clamp(20px, 3.5vh, 40px);
  perspective: 1800px;
}

.xp-feature-slot {
  position: absolute;
  top: 0;
  left: 50%;
  width: clamp(238px, 23vw, 300px);
  transition: transform 0.1s linear, opacity 0.1s linear;
  will-change: transform, opacity;
}

.xp-feature-face,
.xp-feature-back {
  display: flex;
  flex-direction: column;
  min-height: clamp(286px, 32vw, 338px);
  padding: 22px 22px 20px;
  border-radius: 18px;
  box-shadow: 0 26px 64px rgba(74, 54, 36, 0.42), 0 2px 4px rgba(74, 54, 36, 0.18);
}

.xp-feature-face {
  border: 1px solid rgba(33, 28, 23, 0.72);
  background:
    radial-gradient(ellipse at 78% 6%, rgba(192, 92, 56, 0.24), transparent 54%),
    radial-gradient(ellipse at 8% 96%, rgba(92, 130, 96, 0.18), transparent 52%),
    linear-gradient(165deg, #fffdf8, #ece9f2);
  color: var(--xp-cream-ink);
  transition: box-shadow 0.4s var(--xp-ease);
}

.xp-feature-slot:hover .xp-feature-face {
  box-shadow: 0 34px 80px rgba(74, 54, 36, 0.5), 0 0 0 1px rgba(192, 92, 56, 0.24);
}

.xp-feature-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-right: 96px;
  color: var(--xp-cream-muted);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.xp-feature-index {
  font-size: 14px;
  color: #8b7ba6;
}

.xp-feature-face h3 {
  margin: 26px 0 0;
  font-size: clamp(22px, 2.3vw, 29px);
  font-weight: 400;
  letter-spacing: -0.02em;
  line-height: 1.32;
}

.xp-feature-face p {
  margin: 12px 0 0;
  color: var(--xp-cream-muted);
  font-size: 15px;
  line-height: 1.9;
}

.xp-feature-hint {
  margin-top: auto;
  padding-top: 16px;
  color: #9a8fa8;
  font-family: var(--xp-mono);
  font-size: 13px;
  letter-spacing: 0.1em;
}

.xp-feature-back {
  border: 1px solid var(--xp-line-strong);
  background:
    radial-gradient(ellipse at 82% -6%, rgba(192, 92, 56, 0.18), transparent 56%),
    radial-gradient(ellipse at 8% 108%, rgba(92, 130, 96, 0.1), transparent 52%),
    linear-gradient(165deg, #fffcf6 0%, #fffcf6 72%);
  color: var(--xp-ink);
}

.xp-feature-back-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 13px;
  letter-spacing: 0.14em;
}

.xp-feature-back h3 {
  margin: 16px 0 0;
  color: var(--xp-ink-strong);
  font-size: clamp(20px, 2.1vw, 26px);
  font-weight: 400;
  line-height: 1.4;
}

.xp-feature-back p {
  margin: 12px 0 0;
  color: var(--xp-muted);
  font-size: 15px;
  line-height: 1.9;
}

.xp-feature-facts {
  display: grid;
  gap: 8px;
  margin: 16px 0 0;
  padding: 0;
  list-style: none;
}

.xp-feature-facts li {
  padding-bottom: 7px;
  border-bottom: 1px solid var(--xp-line);
  color: var(--xp-ink);
  font-size: 14px;
  line-height: 1.7;
}

.xp-feature-progress {
  position: absolute;
  right: 7%;
  bottom: 22px;
  left: 7%;
  height: 1px;
  background: var(--xp-line);
  overflow: hidden;
}

.xp-feature-progress span {
  display: block;
  height: 100%;
  background: var(--xp-lilac);
  transform-origin: 0 50%;
}

@media (max-width: 760px) {
  .xp-feature-deck {
    height: auto;
  }

  .xp-feature-stage {
    position: relative;
    top: auto;
    min-height: 0;
    padding: 26px 0 34px;
    overflow: visible;
  }

  .xp-feature-head {
    text-align: left;
  }

  .xp-feature-head p {
    margin-left: 0;
  }

  .xp-feature-cards {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    height: auto;
    margin-top: 26px;
  }

  .xp-feature-slot {
    position: relative;
    top: auto;
    left: auto;
    width: auto;
    transform: none !important;
    opacity: 1 !important;
  }

  .xp-feature-face,
  .xp-feature-back {
    min-height: 0;
  }

  .xp-feature-progress {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .xp-feature-deck {
    height: auto;
  }

  .xp-feature-stage {
    position: relative;
    top: auto;
    min-height: 0;
    overflow: visible;
  }

  .xp-feature-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(250px, 100%), 1fr));
    gap: 18px;
    height: auto;
  }

  .xp-feature-slot {
    position: relative;
    top: auto;
    left: auto;
    width: auto;
    transform: none !important;
    opacity: 1 !important;
    transition: none;
  }

  .xp-feature-face,
  .xp-feature-back {
    min-height: 0;
  }

  .xp-feature-progress {
    display: none;
  }
}
</style>
