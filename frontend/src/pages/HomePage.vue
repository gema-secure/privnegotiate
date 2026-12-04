<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import PublicHeader from "../components/PublicHeader.vue";
import ChoiceMap from "../components/stage/ChoiceMap.vue";
import SplitText from "../components/stage/SplitText.vue";
import ScenarioDeck from "../components/deck/ScenarioDeck.vue";
import FeatureDeck, { type FeatureEntry } from "../components/deck/FeatureDeck.vue";
import XpChapterRail from "../components/deck/XpChapterRail.vue";
import { useMotionPreference } from "../composables/useMotionPreference";
import { useScrollChoreography } from "../composables/useScrollChoreography";
import { useScrollStage } from "../composables/useScrollStage";
import { api, errorMessage } from "../api";
import { statusLabel } from "../format";
import { SCENARIO_PRESETS, SCENARIO_VOICE } from "../scenario";
import { getSession } from "../session";
import type { PublicNegotiation } from "../types";
import type { ScenarioEntry } from "../components/deck/types";

const router = useRouter();
const link = ref("");
const error = ref("");

interface SessionRow {
  negotiationId: number;
  displayName: string;
  role: string;
  pub: PublicNegotiation | null;
}

const sessions = ref<SessionRow[]>([]);

function collectSessions(): SessionRow[] {
  const rows: SessionRow[] = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    const matched = key?.match(/^hey-i\.member\.(\d+)$/);
    if (!matched) continue;
    const info = getSession(Number(matched[1]));
    if (!info) continue;
    rows.push({
      negotiationId: Number(matched[1]),
      displayName: info.displayName,
      role: info.role,
      pub: null,
    });
  }
  return rows.sort((left, right) => right.negotiationId - left.negotiationId);
}

async function loadSessions() {
  sessions.value = collectSessions();
  await Promise.all(
    sessions.value.map(async (row) => {
      try {
        const identity = getSession(row.negotiationId);
        if (!identity) return;
        row.pub = await api.publicView(row.negotiationId, identity.token);
      } catch {
        row.pub = null;
      }
    }),
  );
}

const presets = SCENARIO_PRESETS;
const sessionCount = computed(() => String(sessions.value.length).padStart(2, "0"));

const scenarioCards = computed<ScenarioEntry[]>(() => [
  ...presets.map((preset) => ({
    key: preset.key,
    label: preset.label,
    blurb: SCENARIO_VOICE[preset.key].homeDesc,
    emoji: preset.emoji,
    meta: `示例 ${preset.rows.length} 项候选 · 预算 ¥${preset.budgetYuan}`,
  })),
  {
    key: "",
    label: "自定义",
    blurb: "自己填写候选、预算和要问的问题。适合寝室、社团、项目组，或任何需要共同决定的场合。",
    emoji: "✳",
    meta: "从空白开始 · 自由填写",
  },
]);

const chapterIds = ["hero", "scenarios", "join", "sessions", "story"];
const chapters = [
  { id: "hero", label: "起点" },
  { id: "scenarios", label: "场景" },
  { id: "join", label: "加入" },
  { id: "sessions", label: "我的对话" },
  { id: "story", label: "机制" },
];
const { capability } = useMotionPreference();
const reduced = computed(() => capability.value.reduced);
const { state, goToChapter } = useScrollChoreography({ sectionIds: chapterIds, reduced });
const { snapshot } = useScrollStage();

/**
 * Hero recedes as the page scrolls past it: the copy lifts and fades while the
 * visual keeps drifting, so the first screen hands over to the deck instead of
 * simply scrolling away.
 */
const heroCopyStyle = computed(() => {
  if (reduced.value) return {};
  const p = Math.min(1, state.value.progress * 6);
  return {
    transform: `translate3d(0, ${(-p * 120).toFixed(1)}px, 0) scale(${(1 - p * 0.06).toFixed(4)})`,
    opacity: String(Math.max(0, 1 - p * 1.15).toFixed(3)),
    filter: p > 0.02 ? `blur(${(p * 7).toFixed(2)}px)` : "none",
  };
});

const heroVisualStyle = computed(() => {
  if (reduced.value) return {};
  const p = Math.min(1, state.value.progress * 6);
  return {
    transform: `translate3d(0, ${(p * 70).toFixed(1)}px, 0) scale(${(1 + p * 0.1).toFixed(4)})`,
    opacity: String(Math.max(0, 1 - p * 0.9).toFixed(3)),
  };
});

/** The whole page leans slightly into the scroll direction while moving. */
const pageSkewStyle = computed(() => {
  if (reduced.value) return {};
  return { transform: `skewY(${(snapshot.value.velocity * 0.9).toFixed(3)}deg)` };
});

const features: FeatureEntry[] = [
  {
    key: "private",
    index: "01",
    kicker: "PRIVATE",
    title: "个人回答不公开",
    summary: "小议只转交公共结论；发起者看不到你的完整回答、理由和逐项偏好。",
    detail: "每一位成员都在自己的入口里单独作答。回答原文、理由和逐项偏好只留在本人手里，协商过程中不会被汇总成可回溯他人的记录。",
    facts: [
      "公共结论与个人原文分开存储",
      "发起者没有查看他人记录的特权",
      "成员之间互相看不到回答",
    ],
  },
  {
    key: "converge",
    index: "02",
    kicker: "CONVERGE",
    title: "逐轮收窄，不无限追问",
    summary: "组合连续两轮不变或达到轮数上限即进入确认，每轮只问少量候选。",
    detail: "每一轮只展示少量候选，回答后重新求解。组合连续两轮不变，或达到轮数上限，就停止追问进入确认，不会用问题把人拖住。",
    facts: [
      "每轮只问少量候选",
      "连续两轮不变即收敛",
      "达到轮数上限同样收敛",
    ],
  },
  {
    key: "confirm",
    index: "03",
    kicker: "CONFIRM",
    title: "稳定不等于同意",
    summary: "必须每位成员针对同一版本明确接受，结果才标记为全员确认。",
    detail: "求解稳定只说明方案没有再变化，不代表每个人都接受。只有每位成员针对同一版本明确表态，结果才会标记为全员确认。",
    facts: [
      "逐人针对同一版本表态",
      "有异议时保留异议状态",
      "未确认不会被当作同意",
    ],
  },
];

function jumpChapter(id: string) {
  const index = chapterIds.indexOf(id);
  if (index >= 0) goToChapter(index);
}

function scenarioTo(key: string): string {
  return key ? `/negotiations/new?scenario=${key}` : "/negotiations/new";
}

function enterScenario(key: string) {
  router.push(scenarioTo(key));
}

function openInvite() {
  error.value = "";
  const matched = link.value
    .trim()
    .match(/\/join\/(\d+)\/([A-Za-z0-9_-]+)/);
  if (!matched) {
    error.value = "请粘贴发起者给你的完整邀请链接，例如 https://…/join/12/xxxx";
    return;
  }
  router.push(`/join/${matched[1]}/${matched[2]}`);
}

onMounted(() => {
  void loadSessions();
});
</script>

<template>
  <div class="xp-public xp-home-shell">
    <PublicHeader compact />
    <XpChapterRail :chapters="chapters" :active-id="state.activeId" @jump="jumpChapter" />
    <main class="xp-page xp-home" :style="pageSkewStyle">
      <section id="hero" data-chapter-id="hero" class="xp-hero">
        <div class="xp-hero-copy" :style="heroCopyStyle">
          <span class="xp-kicker">TALK IT OUT, PRIVATELY</span>
          <SplitText
            as="h1"
            text="每一种偏好，&#10;都值得被听见。"
            :delay="80"
            :stagger="32"
          />
          <p class="xp-lede">
            小议先私下问每个人想要什么，守住预算与底线，
            再把彼此不同的想法，收束成一份大家都愿意接受的方案。
            成员之间，互相看不到回答。
          </p>
          <div class="xp-hero-actions">
            <router-link to="/negotiations/new" class="xp-link-action xp-link-action--primary">
              <span class="idx">01</span>
              <span>自定义发起一次协商</span>
              <span class="arrow">↗</span>
            </router-link>
            <router-link to="/experience" class="xp-link-action">
              <span class="idx">02</span>
              <span>进入交互预览 · 星轨与方案卡组</span>
              <span class="arrow">↗</span>
            </router-link>
          </div>
          <div class="xp-hero-meta">
            <span><i />3–15 人小组</span>
            <span><i />回答彼此不可见</span>
            <span><i />全员确认才完成</span>
          </div>
        </div>
        <div class="xp-hero-visual" :style="heroVisualStyle">
          <ChoiceMap />
        </div>
      </section>

      <ScenarioDeck
        :presets="scenarioCards"
        :reduced="reduced"
        :create-to="scenarioTo"
        @enter="enterScenario"
      />

      <section id="join" data-chapter-id="join" v-stage class="xp-entry xp-stage-rise">
        <div>
          <span class="xp-kicker">YOU'RE INVITED</span>
          <h2>收到邀请了？</h2>
          <p>
            粘贴发起者发给你的链接，开始你和小议的私聊。
            请使用自己的入口，不要转发给其他人。
          </p>
        </div>
        <form class="xp-entry-form" @submit.prevent="openInvite">
          <input
            v-model="link"
            class="xp-input"
            type="text"
            placeholder="粘贴邀请链接，例如 https://…/join/12/xxxx"
            aria-label="邀请链接"
          />
          <button type="submit" class="xp-btn">进入对话 <span>↗</span></button>
        </form>
        <p v-if="error" class="xp-error">{{ error }}</p>
      </section>

      <section id="sessions" data-chapter-id="sessions" v-stage class="xp-index">
        <div class="xp-section-head xp-stage-rise">
          <h2>我的对话</h2>
          <span class="xp-count">{{ sessionCount }} CONVERSATIONS</span>
        </div>
        <div v-if="sessions.length" class="xp-sessions xp-stage-stagger">
          <router-link
            v-for="(row, index) in sessions"
            :key="row.negotiationId"
            :to="`/n/${row.negotiationId}`"
            class="xp-session"
          >
            <span class="xp-session-idx">{{ String(index + 1).padStart(2, "0") }}</span>
            <span>
              <span class="xp-session-title">{{ row.pub?.title ?? `协商 #${row.negotiationId}` }}</span>
              <span class="xp-session-meta">
                {{ row.pub ? `${statusLabel(row.pub.status)} · 第 ${row.pub.round_no} 轮` : "暂无法读取" }}
              </span>
            </span>
            <span class="xp-session-role">
              {{ row.role === "initiator" ? "发起者" : "参与者" }}<br />{{ row.displayName }}
            </span>
          </router-link>
        </div>
        <div v-else class="xp-empty xp-stage-rise">
          <h3>还没有进行中的对话</h3>
          <p>发起一次，或用邀请链接加入。你的回答只会留在自己的入口里。</p>
        </div>
      </section>

      <div id="story" data-chapter-id="story">
        <FeatureDeck :features="features" :reduced="reduced" />
      </div>

      <footer v-stage class="xp-footer xp-stage-rise" data-chapter-id="footer">
        <span>和议 HEYI · 听见每一种偏好，让相聚刚刚好。</span>
        <div class="xp-home-next">
          <router-link to="/negotiations/new" class="xp-home-next-link">
            发起一次协商 <span aria-hidden="true">↗</span>
          </router-link>
          <span>PRIVATE NEGOTIATION · 2026</span>
        </div>
      </footer>
    </main>
  </div>
</template>

<style scoped>
.xp-link-action--primary {
  background: linear-gradient(90deg, rgba(192, 92, 56, 0.1), transparent 62%);
}

.xp-link-action--primary .idx,
.xp-link-action--primary .arrow {
  color: var(--xp-lilac);
}

.xp-hero-copy > .xp-kicker,
.xp-hero-copy > .xp-lede,
.xp-hero-copy > .xp-hero-actions,
.xp-hero-copy > .xp-hero-meta {
  animation: xp-home-rise 0.78s var(--xp-ease) both;
}

.xp-hero-copy > .xp-kicker {
  animation-delay: 0.04s;
}

.xp-hero-copy > .xp-lede {
  animation-delay: 0.18s;
}

.xp-hero-copy > .xp-hero-actions {
  animation-delay: 0.28s;
}

.xp-hero-copy > .xp-hero-meta {
  animation-delay: 0.38s;
}

.xp-hero-copy {
  transition: opacity 0.12s linear, filter 0.12s linear;
  will-change: transform, opacity, filter;
}

.xp-hero-visual {
  will-change: transform, opacity;
}

.xp-home > .xp-hero,
.xp-home > .xp-entry,
.xp-home > .xp-index,
.xp-home > .xp-footer {
  transform-origin: 50% 0;
}

.xp-home-next {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 18px;
}

.xp-home-next-link {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--xp-line-strong);
  color: var(--xp-ink-strong);
  font-size: 11px;
  letter-spacing: 0.06em;
  transition:
    color 0.25s ease,
    gap 0.25s var(--xp-ease);
}

.xp-home-next-link:hover {
  gap: 16px;
  color: var(--xp-lilac);
}

@keyframes xp-home-rise {
  from {
    opacity: 0;
    transform: translateY(18px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 640px) {
  .xp-home-next {
    justify-content: flex-start;
  }
}

@media (prefers-reduced-motion: reduce) {
  .xp-hero-copy > .xp-kicker,
  .xp-hero-copy > .xp-lede,
  .xp-hero-copy > .xp-hero-actions,
  .xp-hero-copy > .xp-hero-meta {
    animation: none;
  }

  .xp-hero-visual {
    transition: none;
  }
}
</style>