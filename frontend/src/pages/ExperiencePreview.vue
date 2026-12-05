<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";
import ChoiceOrbit from "../components/ChoiceOrbit.vue";
import SharedPlanDeck from "../components/SharedPlanDeck.vue";
import type { OrbitEntry, SharedPlanCard } from "../experience/types";

const mode = ref<"personal" | "shared">("personal");
const scenario = ref<"travel" | "dining" | "dorm">("travel");
const entries: OrbitEntry[] = [
  { id: "first", label: "最初的想法", title: "想玩一点刺激的。", description: "第一轮，你选择了想体验的项目。先表达自己的偏好，不急着替所有人做决定。", choices: ["跳楼机", "鬼屋", "高空秋千"], note: "本轮最想要：跳楼机 · 示例作答" },
  { id: "second", label: "说出顾虑", title: "刺激可以，别太晚。", description: "第二轮，你保留了白天的活动，并明确表达了晚间安排的顾虑。", choices: ["白天游玩", "保留跳楼机", "晚间早点结束"], note: "你的顾虑只在本人回溯中展示" },
  { id: "third", label: "重新考量", title: "换个顺序，也很好。", description: "第三轮，你查看调整后的提案：白天体验项目，傍晚留给轻松的安排。", choices: ["午后游乐场", "傍晚看日落", "晚餐后返程"], note: "你明确接受了这一版安排 · 示例作答" },
  { id: "fourth", label: "最后的决定", title: "保留热爱，一起出发。", description: "回看这条轨迹，你的选择没有消失。它成为共同方案的一部分，原始回答仍只属于你。", choices: ["游乐场体验", "湖边日落", "一起晚餐"], note: "个人回溯结束 · 继续查看公开的共同方案" },
];
const plans: Record<typeof scenario.value, SharedPlanCard[]> = {
  travel: [
    { id: "travel-1", category: "EXPERIENCE", title: "一起，放声尖叫。", subtitle: "第一站 / 午后游乐场", detail: "跳楼机与园区体验，项目参与自选。", facts: ["14:00", "园区活动"], accent: "lilac", symbol: "orbit", previousTitle: "晚间游乐场", change: "活动移到午后，保留游乐场体验。" },
    { id: "travel-2", category: "SLOW DOWN", title: "把时间，交给日落。", subtitle: "第二站 / 湖边慢行", detail: "留一段不用赶路的时间，看落日入湖。", facts: ["17:30", "轻松散步"], accent: "peach", symbol: "moon", previousTitle: "继续游玩园区项目", change: "傍晚改为湖边散步，给行程留出空白。" },
    { id: "travel-3", category: "TOGETHER", title: "好好吃饭，再回家。", subtitle: "第三站 / 相聚晚餐", detail: "一起吃晚餐，结束今天的共同活动。", facts: ["18:30", "晚餐后返程"], accent: "mint", symbol: "spark", previousTitle: "夜场结束后返程", change: "晚餐后返程，取消夜场安排。" },
  ],
  dining: [
    { id: "dining-1", category: "MAIN COURSE", title: "清蒸鲈鱼", subtitle: "主菜 / 鲜香清淡", detail: "清淡主菜，组成今晚的一桌。", facts: ["¥58", "荤菜"], accent: "lilac", symbol: "orbit" },
    { id: "dining-2", category: "ON THE SIDE", title: "蒜蓉西兰花", subtitle: "时蔬 / 清爽搭配", detail: "一份清爽蔬菜，让味道更均衡。", facts: ["¥32", "素菜"], accent: "mint", symbol: "spark" },
    { id: "dining-3", category: "WARM ENDING", title: "菌菇豆腐汤", subtitle: "汤品 / 温暖收尾", detail: "菜品事实以实际菜单为准。", facts: ["¥36", "汤品"], accent: "peach", symbol: "moon" },
  ],
  dorm: [
    { id: "dorm-1", category: "QUIET HOURS", title: "23:00，调低音量。", subtitle: "约定一 / 安静时间", detail: "公共空间保持安静，交流尽量放轻。", facts: ["23:00 后", "共同约定"], accent: "lilac", symbol: "moon" },
    { id: "dorm-2", category: "YOUR SPACE", title: "开一盏，自己的灯。", subtitle: "约定二 / 灯光安排", detail: "关闭主灯后，需要照明时使用台灯。", facts: ["保留台灯", "主灯关闭"], accent: "peach", symbol: "orbit" },
    { id: "dorm-3", category: "STAY CONSIDERATE", title: "晚一点，也轻一点。", subtitle: "约定三 / 晚间活动", detail: "晚间使用耳机，尽量减少外放和走动。", facts: ["佩戴耳机", "减少外放"], accent: "mint", symbol: "spark" },
  ],
};
const cards = computed(() => plans[scenario.value]);
const publicNames = computed(() => scenario.value === 'travel' ? ['午后游乐场', '湖边日落', '相聚晚餐'] : cards.value.map(card => card.title));
const sharedSection = ref<HTMLElement>();
let sectionObserver: IntersectionObserver | undefined;
onMounted(() => {
  sectionObserver = new IntersectionObserver(([entry]) => { mode.value = entry.isIntersecting ? 'shared' : 'personal'; }, { rootMargin: '-40% 0px -40% 0px' });
  if (sharedSection.value) sectionObserver.observe(sharedSection.value);
});
onUnmounted(() => sectionObserver?.disconnect());
const planHeading = computed(() => ({ travel: "先去尖叫，\n再一起看日落。", dining: "口味各有不同，\n这一桌，一起喜欢。", dorm: "给彼此空间，\n让同住变得轻松。" })[scenario.value]);
async function switchMode(value: "personal" | "shared") {
  mode.value = value;
  await nextTick();
  if (value === 'personal') window.scrollTo({ top: 0, behavior: 'smooth' });
  else sharedSection.value?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
</script>

<template>
  <div class="experience-preview">
    <header class="experience-header">
      <router-link to="/" class="experience-brand" aria-label="和议，返回首页"><svg viewBox="0 0 38 38" fill="none" aria-hidden="true"><ellipse cx="19" cy="19" rx="16" ry="7" transform="rotate(-40 19 19)" /><ellipse cx="19" cy="19" rx="16" ry="7" transform="rotate(40 19 19)" /><circle cx="19" cy="19" r="3" /></svg><span>和议<small>HEYI</small></span></router-link>
      <nav class="experience-tabs" aria-label="交互预览页面"><button type="button" :class="{ active: mode === 'personal' }" :aria-current="mode === 'personal' ? 'page' : undefined" @click="switchMode('personal')"><span>01</span> 我的选择轨迹</button><button type="button" :class="{ active: mode === 'shared' }" :aria-current="mode === 'shared' ? 'page' : undefined" @click="switchMode('shared')"><span>02</span> 共同方案</button></nav>
      <span class="experience-demo"><i />交互预览 · 示例数据</span>
    </header>
    <main>
      <ChoiceOrbit :entries="entries" :plan-names="publicNames" :plan-details="cards.map(card => card.detail)" :plan-title="planHeading" plan-status="示例最终方案 V2 · 此处只展示共同决定，个人回答保持私密。" demo @complete="switchMode('shared')" />
      <div ref="sharedSection"><SharedPlanDeck :cards="cards" :title="planHeading" subtitle="不同的偏好，在这里成为一份共同的决定。" status="示例最终方案" :version="2">
        <template #controls><div class="experience-scenarios" aria-label="查看不同场景的方案"><button v-for="item in ([['travel', '旅游方案'], ['dining', '点菜方案'], ['dorm', '寝室约定']] as const)" :key="item[0]" type="button" :class="{ selected: scenario === item[0] }" :aria-pressed="scenario === item[0]" @click="scenario = item[0]">{{ item[1] }}</button></div></template>
      </SharedPlanDeck></div>
    </main>
  </div>
</template>

<style scoped>
.experience-preview{--experience-ink:#3b332b;--experience-muted:#7a6e62;--experience-border:#b9a89321;background:#f6f1e8;min-height:100svh}
.experience-preview--light{--experience-ink:#494050;--experience-muted:#978b9e;--experience-border:#a6988826;background:#eeede8}
.experience-header{position:fixed;left:0;top:0;right:0;height:90px;display:flex;align-items:center;justify-content:space-between;padding:0 5%;border-bottom:1px solid var(--experience-border);z-index:50;color:var(--experience-ink);background:#f6f1e8d9;backdrop-filter:blur(18px);font-family:"Segoe UI","Microsoft YaHei",sans-serif;gap:20px}
.experience-preview--light .experience-header{background:#fbf8f2e8}
.experience-brand{display:flex;align-items:center;gap:11px;color:var(--experience-ink)}.experience-brand svg{width:32px;height:32px;stroke:currentColor;stroke-width:.8}.experience-brand>span{font-size: 19px;letter-spacing:3px;font-weight:400;display:flex;align-items:baseline;gap:11px}.experience-brand small{font-size: 12px;letter-spacing:2.4px;color:var(--experience-muted)}
.experience-tabs{display:flex;align-self:stretch;gap:37px}.experience-tabs button{position:relative;display:flex;align-items:center;gap:9px;border:0;background:transparent;color:var(--experience-muted);font-size: 14px;letter-spacing:1px;padding:0 3px}.experience-tabs button>span{font:12px monospace;opacity:.65}.experience-tabs button.active{color:var(--experience-ink)}.experience-tabs button.active::after{content:"";position:absolute;bottom:-1px;left:3px;right:3px;height:1px;background:#c05c38}
.experience-demo{display:flex;align-items:center;gap:8px;font-size: 13px;letter-spacing:1px;color:var(--experience-muted)}.experience-demo i{height:4px;width:4px;border-radius:50%;background:#a493b7}
.experience-scenarios{display:flex;gap:5px;padding:4px;border:1px solid #a6988830;background:#f1ebe0a0;border-radius:5px}.experience-scenarios button{background:transparent;border:0;border-radius:3px;padding:6px 15px;color:#998ba4;font-size: 13px;letter-spacing:.5px;transition:background .2s,color .2s}.experience-scenarios button.selected{color:#4a3c59;background:#f9f6fa;box-shadow:0 2px 8px #5d53480a}
@media(max-width:800px){.experience-header{padding:0 5%;gap:15px}.experience-tabs{gap:18px}.experience-demo{font-size: 12px;letter-spacing:0}.experience-brand small{display:none}.experience-brand>span{font-size: 17px}.experience-tabs button{font-size: 13px;gap:6px}}
@media(max-width:540px){.experience-header{height:80px;padding:0 6%;align-items:flex-start;padding-top:19px}.experience-brand svg{width:25px;height:25px}.experience-brand>span{font-size: 16px}.experience-brand{gap:6px}.experience-tabs{align-self:stretch;gap:15px;height:61px;padding-top:3px}.experience-tabs button{font-size: 13px;align-items:flex-start;padding-top:4px;gap:5px;letter-spacing:0}.experience-tabs button>span{font-size: 12px;padding-top:2px}.experience-demo{position:absolute;top:54px;right:6%;font-size: 12px;gap:5px;letter-spacing:.4px}.experience-demo i{width:3px;height:3px}.experience-scenarios button{font-size: 13px;padding:6px 12px}}
</style>
