<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import type { OrbitEntry } from "../experience/types";
import type { AscentScene, LightPosition } from "../experience/orbitScene";

const props = withDefaults(defineProps<{
  entries: OrbitEntry[];
  demo?: boolean;
  planNames?: string[];
  planTitle?: string;
  planStatus?: string;
  planDetails?: string[];
  presentation?: "history" | "public-plan";
}>(), { demo: false, planNames: () => [], planTitle: "共同方案", planStatus: "", planDetails: () => [], presentation: "history" });
const emit = defineEmits<{ (event: "complete"): void }>();
const section = ref<HTMLElement>();
const stage = ref<HTMLElement>();
const canvas = ref<HTMLCanvasElement>();
const fallbackCanvas = ref<HTMLCanvasElement>();
const fallback = ref(false);
const publicPlan = computed(() => props.presentation === "public-plan");
const progress = ref(publicPlan.value ? 1 : 0);
const reduced = ref(false);
const lights = ref<LightPosition[]>([]);
const inspected = ref<number | null>(null);
const pointerX = ref(0), pointerY = ref(0);
const viewportWidth = ref(window.innerWidth);
const ready = ref(false);
const finalVisible = computed(() => progress.value > .855);
const chapterProgress = (i: number) => .06 + i / Math.max(1, props.entries.length - 1) * .61;
const activeIndex = computed(() => {
  if (inspected.value !== null) return inspected.value;
  let index = 0, distance = Infinity;
  props.entries.forEach((_, i) => { const d = Math.abs(progress.value - chapterProgress(i));if (d < distance) { index = i;distance = d; } });return index;
});
const number = (v: number) => String(v).padStart(2, "0");
let scene: AscentScene | undefined;
let frame = 0, target = publicPlan.value ? 1 : 0, mouseX = 0, mouseY = 0;
let resizeObserver: ResizeObserver | undefined, visibilityObserver: IntersectionObserver | undefined;
let visible = true, disposed = false, media: MediaQueryList | undefined;
let lastPointer = { x: 0, y: 0, time: 0 };

function readScroll() {
  if (!section.value) return;
  viewportWidth.value = section.value.clientWidth;
  if (publicPlan.value) { target = 1;return; }
  const rect = section.value.getBoundingClientRect();
  target = Math.max(0, Math.min(1, -rect.top / Math.max(1, section.value.offsetHeight - window.innerHeight)));
  inspected.value = null;
}
function goToProgress(value: number) {
  if (!section.value) return;
  const top = window.scrollY + section.value.getBoundingClientRect().top;
  window.scrollTo({ top: top + (section.value.offsetHeight - window.innerHeight) * value, behavior: reduced.value ? "instant" : "smooth" });
}
function goTo(index: number) { goToProgress(chapterProgress(index)); }
function inspect(index: number) { inspected.value = index; }
function movePointer(event: PointerEvent) {
  if (!stage.value || reduced.value) return;
  const rect = stage.value.getBoundingClientRect();
  const x = (event.clientX - rect.left) / rect.width, y = (event.clientY - rect.top) / rect.height;
  mouseX = (x - .5) * 2;mouseY = (y - .5) * 2;
  const now = performance.now(), distance = Math.hypot(x - lastPointer.x, y - lastPointer.y);
  if (now - lastPointer.time > 36 && distance > .006) {
    scene?.ripple(x, y, Math.min(1.6, .6 + distance * 5));
    lastPointer = { x, y, time: now };
    if (stage.value) stage.value.dataset.ripples = String(Number(stage.value.dataset.ripples || 0) + 1);
  }
}
function pointerDown(event: PointerEvent) {
  if (!stage.value || reduced.value) return;
  const rect = stage.value.getBoundingClientRect();scene?.ripple((event.clientX - rect.left) / rect.width, (event.clientY - rect.top) / rect.height, 1.5);
}
function navigate(event: KeyboardEvent) {
  if (publicPlan.value) return;
  if ((event.target as HTMLElement).closest("button, a, input")) return;
  if (["ArrowDown", "ArrowRight"].includes(event.key)) { event.preventDefault();activeIndex.value === props.entries.length - 1 ? goToProgress(1) : goTo(activeIndex.value + 1); }
  if (["ArrowUp", "ArrowLeft"].includes(event.key)) { event.preventDefault();goTo(Math.max(0, activeIndex.value - 1)); }
}
function motionChanged() { reduced.value = media?.matches ?? false; }
watch(() => [props.planNames, props.planDetails] as const, ([names, details]) => scene?.setPlan(names, details), { deep: true });
onMounted(async () => {
  if (!canvas.value) return;
  media = window.matchMedia("(prefers-reduced-motion: reduce)");motionChanged();media.addEventListener("change", motionChanged);
  try { const { createOrbitScene } = await import("../experience/orbitScene");if (disposed) return;scene = createOrbitScene(canvas.value, props.entries.length, props.planNames, props.planDetails); }
  catch {
    fallback.value = true;await nextTick();
    if (disposed || !fallbackCanvas.value) return;
    const { createOrbitScene: createFallback } = await import("../experience/orbitSceneFallback");
    if (disposed) return;
    const old = createFallback(fallbackCanvas.value);
    scene = { resize: old.resize, draw(p, x, y, t) { old.draw(p, x, y, t);return props.entries.map((_, i) => ({ x: 47 + Math.sin(i * 2) * 9, y: 48 + (chapterProgress(i) - p) * 160, visible: Math.abs(chapterProgress(i) - p) < .25 && p < .86, scale: 1 })); }, ripple() {}, setPlan() {}, dispose() {} };
  }
  if (disposed) { scene?.dispose();return; }
  let dirty = true;
  resizeObserver = new ResizeObserver(() => { scene?.resize();readScroll();dirty = true; });
  if (stage.value) resizeObserver.observe(stage.value);
  visibilityObserver = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
  if (section.value) visibilityObserver.observe(section.value);
  scene.resize();readScroll();ready.value = true;
  window.addEventListener("scroll", readScroll, { passive: true });window.addEventListener("resize", readScroll);
  let previousTime = 0, previousProgress = -1;
  function tick(time: number) {
    const delta = Math.min(50, time - (previousTime || time - 16));previousTime = time;
    const factor = reduced.value ? 1 : 1 - Math.exp(-delta / 125);
    progress.value += (target - progress.value) * factor;
    pointerX.value += (mouseX - pointerX.value) * factor;pointerY.value += (mouseY - pointerY.value) * factor;
    if (visible && document.visibilityState === "visible" && (dirty || !reduced.value || Math.abs(previousProgress - progress.value) > .00001)) {
      lights.value = scene!.draw(progress.value, reduced.value ? 0 : pointerX.value, reduced.value ? 0 : pointerY.value, reduced.value ? 0 : time, reduced.value);
      previousProgress = progress.value;dirty = false;
    }
    frame = requestAnimationFrame(tick);
  }frame = requestAnimationFrame(tick);
});
onUnmounted(() => {
  disposed = true;cancelAnimationFrame(frame);resizeObserver?.disconnect();visibilityObserver?.disconnect();media?.removeEventListener("change", motionChanged);scene?.dispose();
  window.removeEventListener("scroll", readScroll);window.removeEventListener("resize", readScroll);
});
</script>

<template>
  <section ref="section" class="choice-orbit" :style="{ height: publicPlan ? '100svh' : `${Math.max(5, entries.length + 2) * 100}svh` }" :aria-label="publicPlan ? '公开最终方案' : '个人选择回溯'">
    <div ref="stage" class="ascent-stage" tabindex="0" role="region" :aria-label="publicPlan ? '公开粒子方案，移动鼠标体验波纹，向下滚动查看完整卡组' : '滚动抬升视角，经过亮斑回看选择，末尾展示共同方案'" :data-presentation="presentation" :data-progress="progress.toFixed(3)" :data-step="activeIndex" :data-ready="ready" :data-renderer="fallback ? 'canvas' : 'webgl'" @pointermove="movePointer" @pointerdown="pointerDown" @pointerleave="mouseX = mouseY = 0" @keydown="navigate">
      <canvas ref="canvas" v-show="!fallback" class="ascent-canvas" aria-hidden="true" />
      <canvas v-if="fallback" ref="fallbackCanvas" class="ascent-canvas" aria-hidden="true" />
      <div class="ascent-shade" aria-hidden="true" />
      <div class="ascent-topline"><span>{{ publicPlan ? 'OUR COMMON GROUND / 共同决定，在这里汇合' : 'THE ASCENT / 每一个亮点，都是一次选择' }}</span><span>{{ finalVisible && planNames.length ? '共同方案 · 仅公开内容' : '个人回溯 · 仅本人可见' }}</span></div>
      <div v-if="!publicPlan" class="ascent-intro" :style="{ opacity: Math.max(0, 1 - progress * 7), transform: `translateY(${-progress * 120}px)`, pointerEvents: progress > .15 ? 'none' : 'auto' }">
        <span class="ascent-kicker">从这里，向上。</span><h1>循着微光，<br />回看每一次选择。</h1><p>滚动抬升视角。靠近一个亮点，<br />看见当时的想法。</p><span class="ascent-scroll">↓ 向下滚动 · 向上穿行</span>
      </div>
      <div class="ascent-crosses" aria-hidden="true"><span v-for="n in 5" :key="n">+</span></div>
      <div v-if="!publicPlan" class="ascent-lights" :aria-hidden="finalVisible || reduced" :inert="finalVisible || reduced" v-show="!reduced">
        <div v-for="(position, index) in lights" :key="entries[index]?.id || index" v-show="position.visible && !finalVisible" class="choice-beacon" :class="{ 'choice-beacon--active': index === activeIndex }" :style="{ left: `${position.x}%`, top: `${position.y}%`, '--beacon-scale': position.scale, '--caption-offset': `${Math.max(16, Math.min(viewportWidth - 306, position.x / 100 * viewportWidth - 145)) - position.x / 100 * viewportWidth}px`, '--caption-top': position.y > 56 ? '-185px' : '45px' }">
          <button type="button" class="choice-beacon-hit" :aria-label="`亮点 ${index + 1}：${entries[index]?.label}`" :aria-expanded="index === activeIndex" @click="inspect(index)"><span /><i /><b>{{ number(index + 1) }}</b></button>
          <div v-if="entries[index]" class="beacon-caption" data-reading :class="{ 'beacon-caption--left': index % 2 === 1 }">
            <span class="beacon-line" /><div class="beacon-copy"><span class="beacon-label">{{ entries[index].label }} <i>/ {{ number(index + 1) }}</i></span><h2>{{ entries[index].title }}</h2>
              <template v-if="index === activeIndex"><p>{{ entries[index].description }}</p><div class="beacon-choices"><span v-for="choice in entries[index].choices" :key="choice">{{ choice }}</span></div><small>{{ entries[index].note }}</small></template>
            </div>
          </div>
        </div>
      </div>
      <article v-if="reduced && !finalVisible && entries[activeIndex]" class="ascent-static-record"><span class="ascent-kicker">{{ entries[activeIndex].label }}</span><h2>{{ entries[activeIndex].title }}</h2><p>{{ entries[activeIndex].description }}</p><div class="beacon-choices"><span v-for="choice in entries[activeIndex].choices" :key="choice">{{ choice }}</span></div><small>{{ entries[activeIndex].note }}</small></article>
      <div class="ascent-altitude" v-if="!finalVisible"><span>ASCENDING</span><strong>{{ Math.round(progress * 1200).toString().padStart(4, '0') }}</strong><span>选择的轨迹，正在展开。</span></div>
      <Transition name="ascent-final">
        <section v-if="finalVisible" class="ascent-final" :class="{ 'ascent-final--compact': planNames.length > 0 && planNames.length <= 3 }" data-reading aria-label="旅程末尾的最终方案">
          <span class="ascent-kicker">{{ planNames.length ? 'OUR COMMON GROUND / 最终方案' : 'YOUR CHOICES / 回溯完成' }}</span>
          <h2>{{ planNames.length ? planTitle : '每一个想法，\n都被好好保留。' }}</h2>
          <p>{{ planNames.length ? (planStatus || '公开的共同决定，个人的原始选择仍然私密。') : '这里只回看你的记录。共同方案仍以正式结果页为准。' }}</p>
          <ol v-if="planNames.length"><li v-for="(name, index) in planNames" :key="`${index}-${name}`"><span>{{ number(index + 1) }}</span>{{ name }}</li></ol>
          <button v-if="demo || planNames.length" type="button" class="ascent-open-plan" @click="emit('complete')">展开完整方案 <span>↗</span></button>
          <button v-else type="button" class="ascent-open-plan" @click="goTo(0)">重新回看 <span>↑</span></button>
        </section>
      </Transition>
      <footer v-if="!publicPlan" class="ascent-footer"><div class="ascent-count">{{ finalVisible ? 'END' : number(activeIndex + 1) }} <span>/ {{ number(entries.length) }}</span></div><nav aria-label="选择轮次"><button v-for="(entry, index) in entries" :key="entry.id" type="button" :class="{ active: index === activeIndex && !finalVisible }" :aria-label="`回看${entry.label}`" @click="goTo(index)"><i /><span>{{ entry.label }}</span></button><button type="button" :class="{ active: finalVisible }" @click="goToProgress(1)"><i /><span>{{ planNames.length ? '最终方案' : '回溯完成' }}</span></button></nav><span class="ascent-pointer-hint">移动鼠标 · 扰动光与波纹</span></footer>
      <footer v-else class="ascent-footer"><span class="ascent-kicker">PUBLIC PLAN · 仅本协商成员可见</span><span class="ascent-pointer-hint">移动鼠标体验波纹 · 向下滚动展开方案</span></footer>
      <span v-if="fallback" class="ascent-fallback">当前设备使用简化画面，选择与方案仍可查看</span>
    </div>
  </section>
</template>

<style scoped>
.choice-orbit{background:#f6f1e8;color:#2e2821;font-family:"Segoe UI","Microsoft YaHei",sans-serif;position:relative;isolation:isolate}
.ascent-stage{height:100svh;min-height:650px;position:sticky;top:0;overflow:hidden;outline-offset:-4px;background:#f6f1e8}
.ascent-canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.ascent-shade{position:absolute;inset:0;pointer-events:none;background:linear-gradient(180deg,#f6f1e8aa,transparent 26%,#f6f1e840 42%,#f6f1e840 64%,transparent 76%,#f6f1e8aa)}
.ascent-topline{position:absolute;top:124px;left:5%;right:5%;display:flex;justify-content:space-between;gap:20px;font-size: 13px;letter-spacing:1.8px;color:#7a6e62}
.ascent-topline>span:last-child{font-size: 13px;letter-spacing:1px;color:#7a6e62}
.ascent-static-record{position:absolute;left:60%;right:7%;top:33%;padding:24px;background:#fffdf8df;border-left:1px solid #c05c3840}.ascent-static-record h2{font-size: 22px;margin:12px 0;color:#211c17}.ascent-static-record p{font-size: 14px;line-height:2;color:#7a6e62}.ascent-static-record small{display:block;margin-top:17px;font-size: 13px;color:#a69888}
.ascent-intro{position:absolute;left:7%;top:28%;max-width:450px;will-change:transform,opacity}
.ascent-kicker{font-size: 13px;letter-spacing:2.5px;color:#c05c38}
.ascent-intro h1{font:350 clamp(32px,4vw,62px)/1.45 "Segoe UI","Microsoft YaHei",sans-serif;letter-spacing:-1.5px;margin:20px 0;color:#2e2821}
.ascent-intro p{font-size: 14px;line-height:2.1;letter-spacing:1px;color:#7a6e62}.ascent-scroll{display:block;font-size: 13px;letter-spacing:2px;margin-top:38px;color:#7a6e62}
.ascent-crosses{position:absolute;top:50%;left:5%;right:5%;display:flex;justify-content:space-between;pointer-events:none;color:#a6988850;font:300 25px monospace}
.ascent-lights{position:absolute;inset:0;pointer-events:none}.choice-beacon{position:absolute;pointer-events:auto;z-index:3;transition:opacity .3s}
.choice-beacon-hit{position:absolute;left:-26px;top:-26px;width:52px;height:52px;background:none;border:0;border-radius:50%;padding:0;color:#211c17}
.choice-beacon-hit>span{position:absolute;inset:12px;border-radius:50%;border:1px solid #c05c3840;box-shadow:0 0 24px #c05c381a;transition:inset .3s,border-color .3s}.choice-beacon-hit>i{position:absolute;left:23px;top:23px;width:6px;height:6px;border-radius:50%;background:#211c17;box-shadow:0 0 12px 4px #c05c3866,0 0 45px 17px #c05c3833}
.choice-beacon-hit>b{position:absolute;top:3px;left:44px;font:12px monospace;color:#a69888;font-weight:400}.choice-beacon--active .choice-beacon-hit>span,.choice-beacon-hit:hover>span{inset:4px;border-color:#c05c3870}.choice-beacon--active .choice-beacon-hit>i{box-shadow:0 0 14px 6px #c05c3880,0 0 65px 25px #c05c3840}
.beacon-caption{position:absolute;left:36px;top:-17px;display:flex;gap:15px;align-items:flex-start;width:340px;pointer-events:none}.beacon-line{margin-top:18px;height:1px;width:38px;background:linear-gradient(90deg,#c05c3870,#c05c3814);flex-shrink:0}.beacon-copy{padding:3px 0 8px;min-width:0;text-shadow:0 0 3px #f6f1e8,0 0 12px #f6f1e8}.beacon-label{font-size: 13px;letter-spacing:2px;color:#c05c38}.beacon-label i{font:12px monospace;color:#a69888;margin-left:9px}.beacon-copy h2{font:400 19px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;letter-spacing:.3px;color:#211c17;margin:8px 0 0}.beacon-copy p{font-size: 13px;line-height:1.9;color:#7a6e62;margin-top:9px}.beacon-choices{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}.beacon-choices>span{font-size: 13px;color:#3b332b;border-bottom:1px solid #c05c3840;padding:3px 0;margin-right:5px}.beacon-copy small{display:block;color:#7a6e62;font-size: 12px;line-height:1.8;margin-top:12px}.beacon-caption--left{left:auto;right:36px;flex-direction:row-reverse;text-align:right}.beacon-caption--left .beacon-choices{justify-content:flex-end}.choice-beacon:not(.choice-beacon--active) .beacon-copy h2{font-size: 15px;color:#a69888}.choice-beacon:not(.choice-beacon--active) .beacon-caption{opacity:.55;width:250px}
.ascent-altitude{position:absolute;left:5%;bottom:17%;display:flex;flex-direction:column;gap:8px;color:#7a6e62;text-shadow:0 0 3px #f6f1e8,0 0 12px #f6f1e8}.ascent-altitude>span:first-child{font:12px monospace;letter-spacing:3px}.ascent-altitude strong{font:300 38px "Segoe UI",sans-serif;letter-spacing:3px;color:#2e2821}.ascent-altitude>span:last-child{font-size: 12px;letter-spacing:1px}
.ascent-final{position:absolute;left:66%;right:6%;top:29%;color:#2e2821}.ascent-final h2{font:350 clamp(28px,3vw,45px)/1.5 "Segoe UI","Microsoft YaHei",sans-serif;white-space:pre-line;letter-spacing:-.7px;margin:20px 0}.ascent-final>p{font-size: 14px;line-height:2;color:#7a6e62;max-width:350px}.ascent-final ol{list-style:none;margin:27px 0 0;padding:0;max-height:26svh;overflow:auto;scrollbar-width:thin}.ascent-final li{border-top:1px solid #745c4620;padding:11px 0;display:flex;gap:18px;font-size: 15px;color:#3b332b}.ascent-final li>span{font:13px monospace;color:#a69888;padding-top:5px}.ascent-open-plan{margin-top:25px;width:100%;padding:13px 0;display:flex;justify-content:space-between;align-items:center;background:transparent;border:0;border-bottom:1px solid #c05c3860;color:#2e2821;font-size: 14px;letter-spacing:1px}.ascent-open-plan>span{font-size: 22px;transition:transform .3s}.ascent-open-plan:hover>span{transform:translate(4px,-4px)}
.ascent-footer{position:absolute;bottom:35px;left:5%;right:5%;display:flex;align-items:center;gap:35px;text-shadow:0 0 3px #f6f1e8,0 0 12px #f6f1e8}.ascent-count{font:13px monospace;min-width:70px;color:#6f6257;letter-spacing:1px}.ascent-count>span{color:#7a6e62;margin-left:7px}.ascent-footer nav{display:flex;gap:24px;align-items:center;max-width:70%;overflow:auto;scrollbar-width:thin}.ascent-footer nav button{border:0;background:none;color:#7a6e62;display:flex;gap:8px;align-items:center;padding:12px 0;font-size: 12px;letter-spacing:1px;white-space:nowrap}.ascent-footer nav i{width:3px;height:9px;background:#b8a48e;transition:height .3s,background .3s}.ascent-footer nav button.active{color:#211c17}.ascent-footer nav button.active i{height:18px;background:#c05c38;box-shadow:0 0 15px #c05c3840}.ascent-pointer-hint{margin-left:auto;font-size: 12px;color:#7a6e62;letter-spacing:1px}.ascent-final-enter-active,.ascent-final-leave-active{transition:opacity .6s,transform .6s}.ascent-final-enter-from,.ascent-final-leave-to{opacity:0;transform:translateY(20px)}.ascent-fallback{position:absolute;bottom:10px;left:5%;font-size: 12px;color:#a69888}
@media(max-width:1000px){.beacon-caption{width:280px}.ascent-final{left:61%;right:6%;top:28%}.ascent-final h2{font-size: 30px}.ascent-footer nav{gap:16px}.ascent-pointer-hint{display:none}}
@media(max-width:640px){.ascent-stage{min-height:740px}.ascent-topline{top:111px;left:6%;right:6%;font-size: 12px;letter-spacing:.5px}.ascent-topline>span:last-child{font-size: 12px;max-width:90px;text-align:right;line-height:1.8}.ascent-intro{left:7%;top:24%;max-width:290px}.ascent-intro h1{font-size: 35px;letter-spacing:-1px}.ascent-kicker{font-size: 12px;letter-spacing:1px}.ascent-intro p{font-size: 13px}.ascent-scroll{font-size: 12px;margin-top:25px}.beacon-caption,.beacon-caption--left{left:32px;right:auto;width:min(45vw,210px);text-align:left;gap:7px;flex-direction:row}.beacon-line{width:10px}.beacon-caption--left .beacon-choices{justify-content:flex-start}.beacon-copy h2{font-size: 16px}.beacon-copy p{font-size: 13px;line-height:1.8}.beacon-label{font-size: 12px;letter-spacing:.5px}.beacon-copy small{font-size: 12px}.beacon-choices{gap:4px;margin-top:8px}.beacon-choices>span{font-size: 12px}.choice-beacon:not(.choice-beacon--active) .beacon-caption{display:none}.ascent-altitude{bottom:19%;left:7%}.ascent-altitude strong{font-size: 29px}.ascent-altitude>span:last-child{max-width:70px;line-height:2}.ascent-footer{left:6%;right:6%;bottom:25px;gap:15px;flex-wrap:wrap}.ascent-footer nav{max-width:100%;order:-1;width:100%;justify-content:space-between;gap:14px}.ascent-footer nav button{font-size: 12px;letter-spacing:0;gap:5px}.ascent-count{font-size: 12px}.ascent-final{left:9%;right:9%;top:52%}.ascent-final h2{font-size: 25px;margin:10px 0}.ascent-final>p{font-size: 13px;line-height:1.8}.ascent-final ol{margin-top:12px;max-height:15svh}.ascent-final li{font-size: 14px;padding:6px 0}.ascent-final li>span{font-size: 12px;padding-top:3px}.ascent-open-plan{font-size: 13px;margin-top:12px;padding:9px 0}.ascent-crosses{font-size: 18px}}
@media(prefers-reduced-motion:reduce){.ascent-final-enter-active,.ascent-final-leave-active{transition:none}.ascent-stage{cursor:auto}}
@media(max-width:640px){.beacon-caption,.beacon-caption--left{left:var(--caption-offset);top:var(--caption-top);right:auto;width:290px;padding:12px 15px;background:linear-gradient(110deg,#fffdf8cc,#fffdf877);border-left:1px solid #c05c3840;flex-direction:row;max-height:178px;overflow-y:auto;scrollbar-width:thin}.beacon-line{display:none}.beacon-copy h2{font-size: 17px;margin-top:6px}.beacon-copy p{font-size: 13px;line-height:1.8}.beacon-copy small{font-size: 12px}.beacon-copy{padding:0}.beacon-label{font-size: 13px}.ascent-topline>span:last-child{white-space:nowrap;max-width:none;font-size: 12px}.ascent-topline{font-size: 12px}}
@media(max-width:640px){.ascent-static-record{top:47%;left:7%;right:7%;max-height:35svh;overflow:auto}.ascent-static-record h2{font-size: 19px}}
.beacon-copy p{font-size: 15px;line-height:1.9;color:#3b332b}.beacon-copy small{font-size: 14px;color:#a69888}.beacon-choices>span{font-size: 15px}.beacon-label{font-size: 14px}.ascent-final>p{font-size: 15px;color:#7a6e62}.ascent-final li{font-size: 16px}.ascent-final li>span{font-size: 14px}.ascent-open-plan{font-size: 15px}.ascent-topline>span:last-child{font-size: 15px}.ascent-final .ascent-kicker{font-size: 14px}
@media(max-width:640px){.ascent-final{top:57%;left:7%;right:7%}.ascent-final h2{font-size: 24px;margin:8px 0}.ascent-final>p{font-size: 14px}.ascent-final ol{margin-top:10px;max-height:13svh}.ascent-final li{font-size: 15px;padding:5px 0}.ascent-open-plan{font-size: 15px;margin-top:9px;padding:7px 0}.ascent-final .ascent-kicker{font-size: 12px}.ascent-topline>span:last-child{font-size: 12px}.beacon-copy h2{font-size: 18px}.beacon-copy p{font-size: 15px}.beacon-copy small{font-size: 13px}.beacon-choices>span{font-size: 14px}.beacon-caption,.beacon-caption--left{max-height:210px}}
@media(max-width:640px){.ascent-final--compact{top:62%}.ascent-final--compact h2{font-size: 22px;margin:6px 0}.ascent-final--compact ol{display:none}.ascent-final--compact .ascent-open-plan{margin-top:12px}}
/* 移动端修正：卡片限高并让出左下角，计数器移到右上，避免与亮点卡片、底部轮次导航互相压盖 */
@media(max-width:640px){.beacon-caption,.beacon-caption--left{width:min(290px,calc(100vw - 32px));max-height:220px}.beacon-copy p{line-height:1.65}.beacon-copy small{line-height:1.6}.ascent-altitude{top:19%;bottom:auto;left:auto;right:6%;align-items:flex-end;text-align:right;gap:3px}.ascent-altitude>span:last-child{display:none}.ascent-altitude strong{font-size:26px;letter-spacing:2px}.ascent-footer nav{gap:6px}.ascent-footer nav button{font-size:11px;letter-spacing:0;gap:4px;padding:10px 0}.ascent-count{font-size:11px;min-width:54px}}
</style>
