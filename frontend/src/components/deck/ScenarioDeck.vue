<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import MagicCard from "./MagicCard.vue";
import { useCardDeck } from "../../composables/useCardDeck";
import type { ScenarioEntry } from "./types";

const props = defineProps<{
  presets: ReadonlyArray<ScenarioEntry>;
  reduced?: boolean;
  createTo?: (key: string) => string;
}>();

const emit = defineEmits<{
  (event: "enter", key: string): void;
}>();

const section = ref<HTMLElement>();
const reduced = computed(() => props.reduced ?? false);
const { progress, spread, deck } = useCardDeck({
  count: computed(() => props.presets.length),
  section,
  reduced,
});
const flipped = ref<Record<string, boolean>>({});
const narrow = ref(window.innerWidth <= 640);
const stageWidth = ref(0);
/** 右侧固定章节导航占用的宽度（含间距），桌面端卡组需要让出这一段。 */
const RAIL_RESERVE = 120;
/** 卡片超过 4 张时导航只留圆点，让出更多横向空间。 */
const RAIL_RESERVE_MANY = 70;
/** 多卡时的最小相邻间隙（卡片不重叠）。 */
const MIN_GAP = 22;
/** 超过 4 张时收窄卡片并压缩间距，否则 1440 宽下两端会被裁切。 */
const many = computed(() => props.presets.length > 4);

function readViewport() {
  narrow.value = window.innerWidth <= 640;
  stageWidth.value = section.value?.clientWidth ?? window.innerWidth;
}

onMounted(() => {
  readViewport();
  window.addEventListener("resize", readViewport, { passive: true });
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", readViewport);
});

function cardStyle(index: number): Record<string, string | number> {
  if (reduced.value || narrow.value) return { zIndex: index + 1 };
  const state = deck.value[index];
  const offset = state?.offset ?? index;
  const amount = spread.value;
  const width = stageWidth.value || window.innerWidth;
  const count = props.presets.length;
  const available = Math.max(360, width - (many.value ? RAIL_RESERVE_MANY : RAIL_RESERVE) - 48);
  // 多卡时按可用宽度反推卡宽，保证相邻卡片之间至少留 MIN_GAP，不互相压盖。
  const cardWidth = many.value
    ? Math.min(248, Math.max(168, (available - (count - 1) * MIN_GAP) / Math.max(1, count)))
    : Math.min(306, Math.max(238, width * 0.24));
  const maxGap = (available - cardWidth) / Math.max(1, count - 1);
  const gap = Math.max(96, Math.min(72 + 240 * amount, maxGap));
  const x = offset * gap;
  const rotate = offset * (9 - 6 * amount) * (many.value ? 0.5 : 1);
  const y = Math.abs(offset) * (20 - 14 * amount);
  // Only the top card stays opaque while gathered, otherwise the stacked
  // cards show each other's text through.
  const isTop = index === props.presets.length - 1;
  const opacity = isTop ? 1 : 0.3 + amount * 0.7;
  return {
    width: `${cardWidth.toFixed(1)}px`,
    transform: `translate3d(calc(-50% + ${x}px), ${y}px, 0) rotate(${rotate}deg) scale(${0.9 + amount * 0.1})`,
    opacity: String(opacity),
    zIndex: index + 1,
  };
}

function cardKey(preset: ScenarioEntry): string {
  return preset.key || "custom";
}

function onFlip(key: string, isFront: boolean) {
  flipped.value = { ...flipped.value, [key]: isFront };
}

function enter(key: string) {
  emit("enter", key);
}

function target(key: string): string {
  return props.createTo?.(key) ?? "";
}
</script>

<template>
  <section
    id="scenarios"
    data-chapter-id="scenarios"
    ref="section"
    class="xp-scenario-deck"
    :class="{ 'xp-scenario-deck--static': reduced, 'xp-scenario-deck--many': many }"
    aria-label="选择协商场景"
  >
    <div class="xp-scenario-stage">
      <header class="xp-scenario-head">
        <span class="xp-kicker">CHOOSE THE OCCASION</span>
        <h2>从哪个场景开始？</h2>
        <p>先选一种聚在一起的理由。小议会替你准备好候选、预算与要问的问题。</p>
      </header>

      <div class="xp-scenario-cards">
        <div
          v-for="(preset, index) in presets"
          :key="cardKey(preset)"
          class="xp-scenario-card"
          :style="cardStyle(index)"
        >
          <MagicCard
            :card-key="cardKey(preset)"
            :title="preset.label"
            :reduced="reduced"
            front-label="翻面看场景说明"
            back-label="回到场景正面"
            @flip="onFlip"
          >
            <template #front>
              <div class="xp-scenario-face">
                <div class="xp-scenario-top">
                  <span class="xp-scenario-index">{{ String(index + 1).padStart(2, "0") }}</span>
                  <span class="xp-scenario-tag">{{ preset.emoji ?? "✳" }} SCENARIO</span>
                </div>
                <div class="xp-scenario-glyph" aria-hidden="true">{{ preset.emoji ?? "✳" }}</div>
                <h3>{{ preset.label }}</h3>
                <p>{{ preset.blurb }}</p>
                <span v-if="preset.meta" class="xp-scenario-meta">{{ preset.meta }}</span>
                <button
                  type="button"
                  class="xp-scenario-enter"
                  :data-target="target(preset.key)"
                  @click="enter(preset.key)"
                >
                  <span>{{ preset.key ? `发起${preset.label}协商` : "从空白开始" }}</span>
                  <span aria-hidden="true">↗</span>
                </button>
              </div>
            </template>
            <template #back>
              <div class="xp-scenario-back">
                <span class="xp-scenario-back-kicker">SCENARIO · {{ preset.label }}</span>
                <h3>{{ preset.label }}，会这样开始。</h3>
                <p>{{ preset.blurb }}</p>
                <dl class="xp-scenario-facts">
                  <div>
                    <dt>候选准备</dt>
                    <dd>{{ preset.meta ?? "由你填写" }}</dd>
                  </div>
                  <div>
                    <dt>隐私边界</dt>
                    <dd>回答仅本人可见</dd>
                  </div>
                  <div>
                    <dt>完成条件</dt>
                    <dd>全员明确接受</dd>
                  </div>
                </dl>
                <button
                  type="button"
                  class="xp-scenario-enter xp-scenario-enter--dark"
                  :data-target="target(preset.key)"
                  @click="enter(preset.key)"
                >
                  <span>{{ preset.key ? `用${preset.label}场景发起` : "自定义发起" }}</span>
                  <span aria-hidden="true">↗</span>
                </button>
              </div>
            </template>
          </MagicCard>
        </div>
      </div>

      <p class="xp-scenario-hint">点击卡片右上角翻面查看说明 · 发起仍由卡片上的按钮完成</p>
      <div class="xp-scenario-progress" aria-hidden="true">
        <span :style="{ width: `${Math.round(progress * 100)}%` }" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.xp-scenario-deck {
  position: relative;
  height: 190svh;
  margin-top: clamp(40px, 7vw, 92px);
  isolation: isolate;
}

.xp-scenario-stage {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 100svh;
  padding: clamp(64px, 9vh, 104px) 0 clamp(42px, 6vh, 74px);
  overflow: hidden;
}

.xp-scenario-head {
  text-align: center;
}

.xp-scenario-head h2 {
  margin: 12px 0 0;
  color: var(--xp-ink-strong);
  font-size: clamp(28px, 3.6vw, 46px);
  font-weight: 400;
  letter-spacing: -0.03em;
  line-height: 1.25;
}

.xp-scenario-head p {
  max-width: 560px;
  margin: 12px auto 0;
  color: var(--xp-muted);
  font-size: 15px;
  line-height: 1.9;
  overflow-wrap: anywhere;
}

.xp-scenario-cards {
  position: relative;
  height: clamp(392px, 47vw, 462px);
  margin-top: clamp(22px, 4vh, 44px);
  perspective: 1600px;
}

/* 桌面端右侧有固定章节导航（.xp-chapter-rail），卡组整体左移让出它的宽度 */
@media (min-width: 901px) {
  .xp-scenario-cards {
    margin-right: 120px;
  }

  .xp-scenario-deck--many .xp-scenario-cards {
    margin-right: 70px;
  }
}

/* 卡片超过 4 张时按可用宽度收窄（宽度由脚本按容器计算），内边距与高度的收紧见文件末尾 */

.xp-scenario-card {
  position: absolute;
  top: 0;
  left: 50%;
  width: clamp(238px, 24vw, 306px);
  transition: transform 0.12s linear, opacity 0.12s linear;
  will-change: transform, opacity;
}

.xp-scenario-face {
  display: flex;
  flex-direction: column;
  min-height: clamp(362px, 44vw, 430px);
  padding: 22px 22px 20px;
  border: 1px solid rgba(33, 28, 23, 0.72);
  border-radius: 18px;
  background:
    radial-gradient(ellipse at 78% 6%, rgba(192, 92, 56, 0.24), transparent 54%),
    radial-gradient(ellipse at 8% 96%, rgba(92, 130, 96, 0.18), transparent 52%),
    linear-gradient(165deg, #fffdf8, #ece9f2);
  box-shadow: 0 26px 64px rgba(74, 54, 36, 0.42), 0 2px 4px rgba(74, 54, 36, 0.18);
  color: var(--xp-cream-ink);
  transition: box-shadow 0.4s var(--xp-ease);
}

.xp-scenario-card:hover .xp-scenario-face {
  box-shadow: 0 34px 80px rgba(74, 54, 36, 0.5), 0 0 0 1px rgba(192, 92, 56, 0.24);
}

.xp-scenario-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-right: 42px;
  color: var(--xp-cream-muted);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.1em;
}

.xp-scenario-tag {
  font-family: var(--xp-font);
  letter-spacing: 0.14em;
}

.xp-scenario-glyph {
  display: grid;
  place-items: center;
  width: clamp(86px, 9vw, 110px);
  height: clamp(86px, 9vw, 110px);
  margin: 18px auto 4px;
  border: 1px solid rgba(46, 40, 33, 0.1);
  border-radius: 50%;
  background: rgba(46, 40, 33, 0.055);
  box-shadow: inset 0 0 34px rgba(46, 40, 33, 0.05);
  font-size: clamp(34px, 4vw, 44px);
  line-height: 1;
}

.xp-scenario-face h3 {
  margin: 10px 0 0;
  font-size: clamp(22px, 2.4vw, 30px);
  font-weight: 400;
  letter-spacing: -0.02em;
  line-height: 1.3;
  text-align: center;
}

.xp-scenario-face p {
  display: -webkit-box;
  margin: 9px 0 0;
  overflow: hidden;
  color: var(--xp-cream-muted);
  font-size: 14px;
  line-height: 1.85;
  text-align: center;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.xp-scenario-meta {
  margin-top: 10px;
  color: var(--xp-cream-muted);
  font-family: var(--xp-mono);
  font-size: 13px;
  letter-spacing: 0.04em;
  text-align: center;
}

.xp-scenario-enter {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  width: 100%;
  margin-top: auto;
  padding: 12px 16px;
  border: 1px solid #2e2821;
  border-radius: 999px;
  background: #2e2821;
  color: #fffdf8;
  font-family: var(--xp-font);
  font-size: 14px;
  letter-spacing: 0.04em;
  cursor: pointer;
  transition:
    transform 0.3s var(--xp-ease),
    background 0.3s ease,
    box-shadow 0.3s ease;
}

.xp-scenario-enter:hover,
.xp-scenario-enter:focus-visible {
  background: #1c1713;
  box-shadow: 0 16px 34px rgba(74, 54, 36, 0.28);
  transform: translateY(-2px);
}

.xp-scenario-enter:focus-visible {
  outline: 2px solid var(--xp-lilac);
  outline-offset: 3px;
}

.xp-scenario-back {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: clamp(300px, 36vw, 376px);
}

.xp-scenario-back-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 13px;
  letter-spacing: 0.14em;
}

.xp-scenario-back h3 {
  margin: 14px 0 0;
  color: var(--xp-ink-strong);
  font-size: clamp(21px, 2.3vw, 28px);
  font-weight: 400;
  line-height: 1.45;
}

.xp-scenario-back p {
  margin: 12px 0 0;
  color: var(--xp-muted);
  font-size: 14px;
  line-height: 1.9;
}

.xp-scenario-facts {
  display: grid;
  gap: 8px;
  margin: 16px 0 0;
  padding: 0;
}

.xp-scenario-facts div {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--xp-line);
}

.xp-scenario-facts dt {
  color: var(--xp-muted);
  font-size: 13px;
  letter-spacing: 0.08em;
}

.xp-scenario-facts dd {
  margin: 0;
  color: var(--xp-ink);
  font-size: 13px;
  text-align: right;
}

.xp-scenario-enter--dark {
  background: var(--xp-lilac);
  border-color: transparent;
  color: #fffaf2;
}

.xp-scenario-enter--dark:hover,
.xp-scenario-enter--dark:focus-visible {
  background: #d07a52;
  color: #fffaf2;
  box-shadow: 0 16px 34px rgba(192, 92, 56, 0.25);
}

.xp-scenario-hint {
  margin: clamp(14px, 2.5vh, 26px) 0 0;
  color: var(--xp-faint);
  font-size: 13px;
  letter-spacing: 0.1em;
  text-align: center;
}

.xp-scenario-progress {
  position: absolute;
  right: 7%;
  bottom: 24px;
  left: 7%;
  height: 1px;
  background: var(--xp-line);
}

.xp-scenario-progress span {
  display: block;
  height: 100%;
  background: var(--xp-lilac);
  transition: width 0.12s linear;
}

@media (max-width: 900px) {
  .xp-scenario-card {
    width: clamp(224px, 32vw, 272px);
  }

  .xp-scenario-card:first-child {
    transform-origin: 100% 50%;
  }
}

@media (max-width: 640px) {
  .xp-scenario-deck {
    height: auto;
    margin-top: 48px;
  }

  .xp-scenario-stage {
    position: relative;
    top: auto;
    min-height: 0;
    padding: 26px 0 34px;
    overflow: visible;
  }

  .xp-scenario-head {
    text-align: left;
  }

  .xp-scenario-head h2 {
    font-size: clamp(28px, 8vw, 36px);
  }

  .xp-scenario-head p {
    margin-left: 0;
    font-size: 15px;
  }

  .xp-scenario-cards {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    height: auto;
    margin-top: 26px;
  }

  .xp-scenario-card {
    position: relative;
    top: auto;
    left: auto;
    width: auto;
    min-width: 0;
    max-width: 100%;
    transform: none !important;
    opacity: 1 !important;
  }

  .xp-scenario-face,
  .xp-scenario-back {
    min-width: 0;
    min-height: 0;
  }

  .xp-scenario-meta {
    overflow-wrap: anywhere;
    white-space: normal;
  }

  .xp-scenario-hint,
  .xp-scenario-progress {
    display: none;
  }

  .xp-scenario-glyph {
    width: 76px;
    height: 76px;
    margin-top: 12px;
    font-size: 32px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .xp-scenario-deck {
    height: auto;
  }

  .xp-scenario-stage {
    position: relative;
    top: auto;
    min-height: 0;
    height: auto;
    overflow: visible;
  }

  .xp-scenario-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(238px, 100%), 1fr));
    gap: 18px;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    height: auto;
  }

  .xp-scenario-card {
    position: relative;
    top: auto;
    left: auto;
    width: auto;
    min-width: 0;
    max-width: 100%;
    opacity: 1 !important;
    transform: none !important;
    transition: none;
  }

  .xp-scenario-face,
  .xp-scenario-back {
    min-width: 0;
    min-height: 0;
  }

  .xp-scenario-hint,
  .xp-scenario-progress {
    display: none;
  }
}

/* 多卡（>4）时收紧卡片内边距、高度与图形尺寸，必须写在基础规则之后才能覆盖 */
@media (min-width: 901px) {
  .xp-scenario-deck--many .xp-scenario-face {
    min-height: 372px;
    padding: 18px 16px 16px;
  }

  .xp-scenario-deck--many .xp-scenario-glyph {
    width: 82px;
    height: 82px;
    margin-top: 12px;
    font-size: 32px;
  }

  /* 卡宽收窄后按钮文字容易折行，收紧内边距并禁止换行 */
  .xp-scenario-deck--many .xp-scenario-enter {
    gap: 8px;
    padding: 12px 14px;
    font-size: 14px;
    white-space: nowrap;
  }
}
</style>