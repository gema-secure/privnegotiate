<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import type { SharedPlanCard } from "../experience/types";

const props = withDefaults(defineProps<{
  cards: SharedPlanCard[];
  title?: string;
  subtitle?: string;
  status?: string;
  version?: number;
}>(), {
  title: "不同的想法，\n在这里成为共同方案。",
  subtitle: "留下共同的决定，保留各自的空间。",
  status: "共同方案",
  version: 1,
});
const section = ref<HTMLElement>();
const progress = ref(0);
const overrides = ref<Record<string, boolean>>({});
const hovered = ref("");
const tiltX = ref(0);
const tiltY = ref(0);
const width = ref(window.innerWidth);
const reduced = ref(false);
let target = 0;
let frame = 0;
let media: MediaQueryList;
let resizeObserver: ResizeObserver | undefined;
const spread = computed(() => reduced.value ? 1 : Math.max(0, Math.min(1, progress.value / .55)));
const step = (v: number) => { const t = Math.max(0, Math.min(1, v)); return t * t * (3 - 2 * t); };
const activeCards = computed(() => props.cards.slice(0, 6));

function reveal(index: number) { return reduced.value ? 1 : step((progress.value - .19 - index * .055) / .43); }
function isFront(card: SharedPlanCard, index: number) { return overrides.value[card.id] ?? reveal(index) > .5; }
function rotation(card: SharedPlanCard, index: number) {
  if (card.id in overrides.value) return overrides.value[card.id] ? 0 : 180;
  return (1 - reveal(index)) * 180;
}
function cardStyle(card: SharedPlanCard, index: number) {
  const center = (activeCards.value.length - 1) / 2;
  const offset = index - center;
  const gap = Math.min(290, (width.value - 100) / Math.max(1, activeCards.value.length));
  const x = offset * (34 + (gap - 34) * step(spread.value));
  const rotate = reduced.value ? 0 : offset * (12 - step(spread.value) * 9);
  const isHovered = !reduced.value && hovered.value === card.id;
  const y = Math.abs(offset) * (12 - spread.value * 9) - (isHovered ? 14 : 0);
  return {
    transform: `translate3d(calc(-50% + ${x}px), ${y}px, 0) rotate(${rotate}deg) perspective(1200px) rotateX(${isHovered ? tiltX.value : 0}deg) rotateY(${isHovered ? tiltY.value : 0}deg)`,
    zIndex: isHovered ? 12 : index + 1,
    '--card-accent': card.accent === 'peach' ? '#e3ac72' : card.accent === 'mint' ? '#5c8260' : '#c8c2e5',
  };
}
function pointer(event: PointerEvent, id: string) {
  if (event.pointerType === "touch" || reduced.value) return;
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
  hovered.value = id;
  tiltX.value = -(event.clientY - rect.top - rect.height / 2) / rect.height * 12;
  tiltY.value = (event.clientX - rect.left - rect.width / 2) / rect.width * 12;
}
function flip(card: SharedPlanCard, index: number) { overrides.value = { ...overrides.value, [card.id]: !isFront(card, index) }; }
function readScroll() {
  width.value = section.value?.clientWidth || window.innerWidth;
  if (!section.value) return;
  const rect = section.value.getBoundingClientRect();
  target = Math.max(0, Math.min(1, -rect.top / Math.max(1, section.value.offsetHeight - window.innerHeight)));
}
function revealAll() {
  overrides.value = Object.fromEntries(activeCards.value.map(card => [card.id, true]));
}
function restart() {
  overrides.value = {};
  if (!section.value) return;
  window.scrollTo({ top: window.scrollY + section.value.getBoundingClientRect().top, behavior: reduced.value ? "instant" : "smooth" });
}
function motionChanged() { reduced.value = media.matches; }
watch(() => props.cards, () => { overrides.value = {}; hovered.value = ""; });
onMounted(() => {
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  motionChanged();
  media.addEventListener("change", motionChanged);
  readScroll();
  resizeObserver = new ResizeObserver(readScroll);
  if (section.value) resizeObserver.observe(section.value);
  window.addEventListener("scroll", readScroll, { passive: true });
  window.addEventListener("resize", readScroll);
  let last = 0;
  function tick(time: number) {
    const dt = Math.min(50, time - (last || time - 16));
    last = time;
    progress.value += (target - progress.value) * (reduced.value ? 1 : 1 - Math.exp(-dt / 100));
    frame = requestAnimationFrame(tick);
  }
  frame = requestAnimationFrame(tick);
});
onUnmounted(() => {
  cancelAnimationFrame(frame);
  resizeObserver?.disconnect();
  media?.removeEventListener("change", motionChanged);
  window.removeEventListener("scroll", readScroll);
  window.removeEventListener("resize", readScroll);
});
</script>

<template>
  <section ref="section" class="shared-deck" :class="{ 'shared-deck--many': cards.length > 3 }" aria-label="面向所有成员的共同方案">
    <div class="deck-stage" :data-progress="progress.toFixed(3)">
      <div class="deck-grid" aria-hidden="true" />
      <div class="deck-kicker"><span>OUR COMMON GROUND</span><span><i />{{ status }} · V{{ version }}</span></div>
      <div class="deck-heading"><h1 :title="title">{{ title }}</h1><p>{{ subtitle }}</p></div>
      <div class="deck-controls"><slot name="controls" /></div>
      <div class="deck-cards" :style="{ '--count': activeCards.length }">
        <button v-for="(card, index) in activeCards" :key="card.id" type="button" class="deck-card" :style="cardStyle(card, index)" :aria-label="`${isFront(card, index) ? '翻到背面' : '展开'}：${card.title}`" :aria-pressed="isFront(card, index)" :data-card="card.id" @pointermove="pointer($event, card.id)" @pointerleave="hovered = ''" @focus="hovered = card.id" @blur="hovered = ''" @click="flip(card, index)">
          <span class="deck-card-inner" :style="{ transform: `rotateY(${rotation(card, index)}deg)` }">
            <span class="deck-face deck-front" :inert="!isFront(card, index)" :aria-hidden="!isFront(card, index)">
              <span class="deck-card-meta"><span>{{ String(index + 1).padStart(2, '0') }} / {{ card.category }}</span><span>↗</span></span>
              <span class="deck-art">
                <svg viewBox="0 0 240 195" fill="none" aria-hidden="true">
                  <defs><linearGradient :id="`sphere-${card.id}`" x1="65" y1="40" x2="170" y2="155" gradientUnits="userSpaceOnUse"><stop stop-color="#faf9f5" /><stop offset=".42" stop-color="#cdc5d8" /><stop offset="1" stop-color="#656075" /></linearGradient><clipPath :id="`clip-${card.id}`"><circle cx="120" cy="97" r="56" /></clipPath></defs>
                  <template v-if="card.symbol === 'orbit'">
                    <circle cx="120" cy="97" r="56" :fill="`url(#sphere-${card.id})`" />
                    <g :clip-path="`url(#clip-${card.id})`" stroke="#575263" stroke-width=".6" opacity=".35"><ellipse v-for="n in 8" :key="n" cx="120" :cy="45+n*13" rx="59" :ry="8+n*2" /><ellipse cx="120" cy="97" rx="23" ry="56" /><ellipse cx="120" cy="97" rx="43" ry="56" /></g>
                    <ellipse cx="120" cy="97" rx="99" ry="26" transform="rotate(-28 120 97)" stroke="#514563" stroke-width="1.2" /><ellipse cx="120" cy="97" rx="91" ry="32" transform="rotate(28 120 97)" stroke="#514563" stroke-width=".6" opacity=".5" /><circle cx="200" cy="52" r="5" fill="#504362" /><path d="M27 157h20M37 147v20" stroke="#756586" stroke-width=".8" />
                  </template>
                  <template v-else-if="card.symbol === 'moon'">
                    <circle cx="120" cy="97" r="68" stroke="#796756" stroke-width=".7" opacity=".35" /><circle cx="120" cy="97" r="54" fill="#bd8c6a" /><path d="M66 97a54 54 0 0 0 108 0Z" fill="#dbb99e" /><path v-for="n in 7" :key="n" :d="`M${47+n*3} ${103+n*9} Q120 ${94+n*9} ${193-n*3} ${103+n*9}`" stroke="#876e58" stroke-width=".7" opacity=".5" /><path d="M30 97h180M120 20v11M120 163v11" stroke="#77624f" stroke-width=".7" /><circle cx="190" cy="46" r="4" stroke="#77624f" stroke-width=".8" />
                  </template>
                  <template v-else>
                    <circle cx="120" cy="97" r="66" stroke="#607568" stroke-width=".6" opacity=".4" /><path d="M120 28C126 74 143 91 189 97C143 103 126 120 120 166C114 120 97 103 51 97C97 91 114 74 120 28Z" fill="#7a9985" /><path d="M120 43C124 78 139 93 173 97C139 101 124 116 120 151C116 116 101 101 67 97C101 93 116 78 120 43Z" stroke="#cfdfd2" stroke-width=".7" /><circle cx="120" cy="97" r="13" fill="#e1eade" /><circle cx="187" cy="38" r="3" fill="#6f8a76" /><path d="M39 148h16M47 140v16" stroke="#6f8a76" />
                  </template>
                </svg>
              </span>
              <span class="deck-card-copy"><span class="deck-card-category">{{ card.subtitle }}</span><strong>{{ card.title }}</strong><span class="deck-card-detail">{{ card.detail }}</span><span class="deck-card-facts"><span v-for="fact in card.facts" :key="fact">{{ fact }}</span></span></span>
              <span class="deck-card-bottom"><span>共同方案 · 公开内容</span><span>翻面 ↻</span></span>
            </span>
            <span class="deck-face deck-back" :inert="isFront(card, index)" :aria-hidden="isFront(card, index)">
              <span class="deck-back-top">HEYI <i>和议</i><span>PLAN {{ String(index + 1).padStart(2, '0') }}</span></span>
              <template v-if="card.id in overrides">
                <span class="deck-comparison"><span class="deck-comparison-label">{{ card.previousTitle ? '公开提案对比' : '共同方案详情' }}</span><span v-if="card.previousTitle" class="deck-previous"><small>前一版</small><span>{{ card.previousTitle }}</span></span><span class="deck-current"><small>最终方案 · V{{ version }}</small><strong>{{ card.title }}</strong></span><span class="deck-change">{{ card.change || card.detail }}</span><span class="deck-comparison-note">只展示公开方案，不展示个人调整原因。</span></span>
              </template>
              <template v-else><span class="deck-back-art" aria-hidden="true"><i /><i /><i /><span>和</span></span><span class="deck-back-title">各有引力，<br />一起成行。</span></template>
              <span class="deck-back-bottom">{{ card.id in overrides ? '点击返回方案正面' : '滚动展开 · 点击翻面' }} <span>↗</span></span>
            </span>
          </span>
        </button>
      </div>
      <div class="deck-mobile-hint">左右滑动查看 · 点击卡片翻面</div>
      <div v-if="cards.length > 6" class="deck-extra">其余 {{ cards.length - 6 }} 项请在下方完整组合中查看。</div>
      <footer class="deck-footer"><span><i /> 这里展示共同决定，个人选择仍然私密。</span><div><button type="button" @click="restart">重新展开 ↻</button><button type="button" class="deck-open" @click="revealAll">一键查看方案 <span>↗</span></button></div></footer>
      <div class="deck-scroll-progress" aria-hidden="true"><span :style="{ width: `${progress * 100}%` }" /></div>
    </div>
  </section>
</template>

<style scoped>
.shared-deck{height:280svh;position:relative;background:#f1ede4;color:#2e2821;font-family:"Segoe UI","Microsoft YaHei",sans-serif;isolation:isolate}
.deck-stage{height:100svh;min-height:740px;position:sticky;top:0;overflow:hidden;background:radial-gradient(ellipse at 50% 75%,#e7dfd4 0,transparent 57%),#f1ede4}
.deck-grid{position:absolute;inset:0;opacity:.2;pointer-events:none;background-image:linear-gradient(#a6988817 1px,transparent 1px),linear-gradient(90deg,#a6988817 1px,transparent 1px);background-size:100px 100px;mask-image:linear-gradient(transparent,black)}
.deck-kicker{position:absolute;left:6%;right:6%;top:126px;display:flex;align-items:center;justify-content:space-between;font-size: 13px;letter-spacing:2.5px;color:#7a7484}.deck-kicker>span:last-child{letter-spacing:1px;font-size: 13px;display:flex;align-items:center;gap:7px}.deck-kicker i{height:5px;width:5px;border-radius:50%;background:#7b8d77}
.deck-heading{position:absolute;top:19%;left:0;right:0;text-align:center}.deck-heading h1{font-family:inherit;font-size:clamp(31px,3vw,48px);font-weight:400;line-height:1.4;letter-spacing:-1.7px;white-space:pre-line;color:#302c38}.deck-heading p{font-size: 14px;color:#8b8072;letter-spacing:1px;margin:14px 0 0}
.deck-controls{position:absolute;top:37%;left:0;right:0;display:flex;align-items:center;justify-content:center}
.deck-heading h1{max-width:min(90%,900px);margin:0 auto;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.deck-heading p{max-width:min(88%,700px);margin-left:auto;margin-right:auto;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.deck-cards{position:absolute;left:0;right:0;top:43%;height:380px;perspective:1800px}
.deck-card{position:absolute;left:50%;top:0;width:252px;height:352px;padding:0;background:transparent;border:0;border-radius:9px;color:#2e2821;text-align:left;transform-style:preserve-3d;transition:transform .16s ease-out;will-change:transform;touch-action:pan-y}
.deck-card:focus-visible{outline:2px solid #c05c38;outline-offset:7px}.deck-card-inner{position:relative;display:block;width:100%;height:100%;transform-style:preserve-3d;transition:transform .15s linear}
.deck-face{position:absolute;inset:0;border-radius:9px;backface-visibility:hidden;-webkit-backface-visibility:hidden;overflow:hidden;box-shadow:0 15px 40px #4a3f3420,0 2px 3px #4a3f3412;border:1px solid #fffdf890;display:flex;flex-direction:column}
.deck-front{background:#fffdf8}.deck-card-meta{display:flex;justify-content:space-between;padding:15px 17px;font-size: 12px;letter-spacing:1.1px;color:#81738e}.deck-card-meta>span:last-child{font-size: 15px;line-height:1}
.deck-art{margin:0 12px;background:var(--card-accent);border-radius:3px;height:156px;display:flex;align-items:center;justify-content:center;overflow:hidden}.deck-art svg{height:100%;width:100%}
.deck-card-copy{padding:15px 18px 0;display:flex;flex-direction:column}.deck-card-category{font-size: 12px;color:#9a8c9d;letter-spacing:1.5px}.deck-card-copy strong{font-size: 20px;font-weight:500;letter-spacing:-.4px;margin:5px 0}.deck-card-detail{font-size: 13px;color:#948b99;line-height:1.7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.deck-card-facts{display:flex;gap:7px;margin-top:10px}.deck-card-facts>span{font-size: 12px;border:1px solid #a698881f;border-radius:3px;padding:2px 5px;color:#857a6d}
.deck-card-bottom{margin:auto 18px 0;display:flex;justify-content:space-between;border-top:1px solid #c05c381a;padding:10px 0;font-size: 12px;color:#9a8c9f;letter-spacing:.6px}
.deck-back{transform:rotateY(180deg);background:#fffcf6;color:#d3c7e3;border-color:#b9a89340;background-image:radial-gradient(ellipse at 50% 20%,#8b807250,transparent 65%)}
.deck-back-top{display:flex;gap:8px;align-items:center;margin:20px 20px 0;font-size: 14px;letter-spacing:2px}.deck-back-top i{font-style:normal;font-size: 13px;letter-spacing:1px;opacity:.7}.deck-back-top>span{margin-left:auto;font-size: 12px;color:#93859e;letter-spacing:1px}
.deck-back-art{position:relative;display:block;height:145px;margin:20px 0 0}.deck-back-art>i{position:absolute;top:50%;left:50%;height:111px;width:111px;border:1px solid #c05c3870;border-radius:50%;transform:translate(-50%,-50%) rotate(-32deg) scaleX(.42)}.deck-back-art>i:nth-child(2){transform:translate(-50%,-50%) rotate(32deg) scaleX(.42)}.deck-back-art>i:nth-child(3){transform:translate(-50%,-50%) rotate(90deg) scaleX(.42)}.deck-back-art>span{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font-size: 26px;font-weight:300;color:#d4bbec}
.deck-back-title{font-size: 22px;letter-spacing:2px;line-height:1.6;margin:2px 22px 0;font-weight:300}.deck-back-bottom{display:flex;justify-content:space-between;margin:auto 20px 0;padding:13px 0 16px;border-top:1px solid #b9a89330;font-size: 12px;letter-spacing:1px;color:#9585a5}.deck-back-bottom>span{font-size: 16px;color:#bea0d7;line-height:1}
.deck-footer{position:absolute;bottom:37px;left:6%;right:6%;display:flex;align-items:center;justify-content:space-between;gap:20px;font-size: 13px;letter-spacing:.8px;color:#8a8096}.deck-footer>span{display:flex;align-items:center;gap:9px}.deck-footer>span i{width:4px;height:4px;border-radius:50%;background:#93829f}.deck-footer>div{display:flex;gap:20px;align-items:center}.deck-footer button{border:0;background:transparent;color:#8c7d9a;padding:12px 0;font-size: 13px}.deck-footer .deck-open{display:flex;align-items:center;gap:22px;border-radius:4px;padding:12px 18px;background:#322b40;color:#e9e1f2;font-size: 13px}.deck-open>span{font-size: 16px;transition:transform .2s}.deck-open:hover>span{transform:translate(3px,-3px)}
.deck-scroll-progress{position:absolute;bottom:0;left:0;right:0;height:2px;background:#745c4613}.deck-scroll-progress>span{display:block;height:100%;background:#c05c38}
.deck-extra{position:absolute;bottom:100px;left:0;right:0;text-align:center;font-size: 13px;color:#8a8096}
.deck-mobile-hint{display:none}
.deck-comparison{display:flex;flex-direction:column;padding:22px 21px 0;overflow:auto;scrollbar-width:thin}.deck-comparison-label{font-size: 13px;letter-spacing:2px;color:#b19ac7;margin-bottom:19px}.deck-previous,.deck-current{display:flex;flex-direction:column;gap:6px}.deck-previous small,.deck-current small{font-size: 12px;letter-spacing:1px;color:#907d9f}.deck-previous>span{font-size: 15px;color:#ab9bb8;text-decoration:line-through;text-decoration-color:#b9a89366}.deck-current{border-top:1px solid #b9a89324;margin-top:13px;padding-top:13px}.deck-current strong{font-size: 18px;font-weight:400;line-height:1.6;color:#e2d2ef}.deck-change{font-size: 13px;line-height:1.9;color:#b2a0c0;margin-top:12px}.deck-comparison-note{font-size: 12px;color:#897595;line-height:1.8;margin-top:15px;padding-bottom:10px}
.shared-deck--many .deck-card{width:200px;height:325px}.shared-deck--many .deck-art{height:135px}.shared-deck--many .deck-card-copy strong{font-size: 18px}
@media(min-height:950px){.deck-cards{top:42%}.deck-card{width:285px;height:400px}.deck-art{height:185px}.deck-card-copy{padding-top:19px}.deck-card-copy strong{font-size: 23px}.deck-card-detail{font-size: 13px}.deck-card-facts{margin-top:15px}.deck-back-art{height:180px}}
@media(max-width:900px){.deck-card{width:220px;height:330px}.deck-art{height:140px}.deck-card-copy strong{font-size: 18px}.deck-card-copy{padding:13px 16px 0}.deck-back-title{font-size: 20px}.deck-cards{top:44%}.deck-controls{top:38%}.deck-heading{top:22%}}
@media(max-width:640px){.shared-deck{height:240svh}.deck-stage{min-height:780px}.deck-kicker{top:112px;left:7%;right:7%;font-size: 12px;letter-spacing:1px}.deck-kicker>span:last-child{font-size: 12px;letter-spacing:0}.deck-heading{top:22%;left:7%;right:7%}.deck-heading h1{font-size: 31px;letter-spacing:-1px}.deck-heading p{font-size: 13px;line-height:1.8;max-width:290px;margin:13px auto 0}.deck-controls{top:37%}.deck-cards{top:46%;height:285px}.deck-card{width:158px;height:278px}.deck-card-meta{padding:12px;font-size: 12px;letter-spacing:0}.deck-art{height:113px;margin:0 8px}.deck-card-copy{padding:12px 12px 0}.deck-card-copy strong{font-size: 16px}.deck-card-category{font-size: 12px;letter-spacing:0}.deck-card-detail{font-size: 12px}.deck-card-facts{gap:4px;flex-wrap:wrap;margin-top:7px}.deck-card-facts>span{font-size: 12px;padding:1px 3px}.deck-card-bottom{margin:0 12px;margin-top:auto;padding:8px 0;font-size: 12px;letter-spacing:0}.deck-back-top{margin:15px 12px 0;font-size: 12px;gap:5px}.deck-back-top i{font-size: 12px}.deck-back-top>span{font-size: 12px}.deck-back-art{height:116px;margin-top:10px}.deck-back-art>i{width:85px;height:85px}.deck-back-art>span{font-size: 21px}.deck-back-title{font-size: 17px;line-height:1.5;margin:0 13px}.deck-back-bottom{margin: auto 12px 0;padding:12px 0;font-size: 12px;letter-spacing:0}.deck-footer{bottom:22px;left:7%;right:7%;flex-direction:column-reverse;gap:18px;align-items:stretch}.deck-footer>span{font-size: 12px;letter-spacing:0;justify-content:center}.deck-footer>div{justify-content:space-between}.deck-footer button{font-size: 13px}.deck-footer .deck-open{font-size: 13px;padding:9px 14px}.deck-extra{bottom:110px}.shared-deck--many .deck-cards{overflow-x:auto;display:flex;gap:12px;padding:0 7%;height:310px}.shared-deck--many .deck-card{position:relative;left:auto;flex-shrink:0;width:180px;height:290px;transform:none!important}.shared-deck--many .deck-art{height:120px}}
@media(prefers-reduced-motion:reduce){.deck-card,.deck-card-inner{transition:none}}
@media(max-width:640px){.deck-cards,.shared-deck--many .deck-cards{display:flex;gap:18px;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;scrollbar-width:none;padding:10px max(24px,calc((100% - 236px)/2)) 18px;height:350px;top:43%}.deck-cards::-webkit-scrollbar{display:none}.deck-card,.shared-deck--many .deck-card{position:relative;left:auto;width:236px;height:316px;flex:0 0 236px;transform:none!important;scroll-snap-align:center;touch-action:pan-x pan-y pinch-zoom}.deck-art,.shared-deck--many .deck-art{height:139px}.deck-card-copy{padding:13px 16px 0}.deck-card-copy strong,.shared-deck--many .deck-card-copy strong{font-size: 19px}.deck-card-category{font-size: 12px}.deck-card-detail{font-size: 13px}.deck-card-facts>span{font-size: 12px}.deck-card-bottom{font-size: 12px;margin: auto 16px 0}.deck-back-art{height:136px}.deck-back-title{font-size: 21px;margin-left:20px}.deck-back-top{margin:18px 18px 0;font-size: 13px}.deck-back-top i{font-size: 12px}.deck-back-top>span{font-size: 12px}.deck-back-bottom{margin: auto 18px 0;font-size: 12px}.deck-mobile-hint{display:block;position:absolute;top:calc(43% + 350px);left:0;right:0;text-align:center;font-size: 12px;color:#9b8ca4;letter-spacing:1px}}
@media(max-width:640px){.deck-comparison{padding:17px 18px 0}.deck-comparison-label{margin-bottom:12px}.deck-current strong{font-size: 17px}.deck-change{font-size: 13px;margin-top:9px}.deck-comparison-note{font-size: 12px;margin-top:9px}.deck-card-detail{font-size: 13px}.deck-card-facts>span{font-size: 13px}.deck-card-category{font-size: 13px}}
</style>
