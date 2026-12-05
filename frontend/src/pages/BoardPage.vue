<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { showConfirmDialog, showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import AttributeChips from "../components/AttributeChips.vue";
import PendingAttributeChecks from "../components/PendingAttributeChecks.vue";
import XpCardDeck from "../components/deck/XpCardDeck.vue";
import XpChapterRail from "../components/deck/XpChapterRail.vue";
import { useMotionPreference } from "../composables/useMotionPreference";
import { useScrollChoreography } from "../composables/useScrollChoreography";
import { api, errorMessage } from "../api";
import { statusLabel, statusTone, yuan } from "../format";
import { TERMINAL_STATUSES } from "../polling";
import { iconForCategory, paletteFor, resolveScenario, SCENARIO_VOICE } from "../scenario";
import { useNegotiationState } from "../useNegotiationState";
import type { Candidate } from "../types";
import type { XpCardDeckItem } from "../components/deck/types";

const route = useRoute();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, invited, isInitiator, canCloseRound, refresh, polling } = useNegotiationState(id, { history: true });

const busy = ref(false);
const tab = ref<"recommended" | "all">("recommended");


const recommendation = computed(() => pub.value?.recommendation ?? null);
// 场景自适应语气：优先用服务端持久化的场景，缺失时才按分类与候选名识别
const voice = computed(() => {
  const candidates = pub.value?.candidates ?? [];
  return SCENARIO_VOICE[
    resolveScenario(
      pub.value?.scenario_key,
      candidates.map((item) => item.category),
      candidates.map((item) => item.name),
    )
  ];
});
const recommendedIds = computed(() => new Set(recommendation.value?.candidate_ids ?? []));
const candidateMap = computed(
  () => new Map((pub.value?.candidates ?? []).map((item) => [item.candidate_id, item])),
);
const visibleCandidates = computed(() => {
  const all = pub.value?.candidates ?? [];
  if (tab.value === "all" || !recommendation.value) return all;
  return all.filter((item) => recommendedIds.value.has(item.candidate_id));
});
const recommendedCandidates = computed(() =>
  (recommendation.value?.candidate_ids ?? [])
    .map((cid) => candidateMap.value.get(cid))
    .filter((item): item is NonNullable<typeof item> => item !== undefined),
);
const remaining = computed(() => {
  if (!recommendation.value || !pub.value) return null;
  return pub.value.conditions.budget_cents - recommendation.value.total_cost_cents;
});

interface BoardDeckItem extends XpCardDeckItem {
  candidate: Candidate;
}

const deckItems = computed<BoardDeckItem[]>(() =>
  visibleCandidates.value.map((candidate) => ({
    cardKey: candidate.candidate_id,
    title: candidate.name,
    candidate,
  })),
);

function posterStyle(cardKey: string): Record<string, string> {
  const candidate = candidateMap.value.get(cardKey);
  if (!candidate) return {};
  const palette = paletteFor(candidate.category, candidate.name);
  return { "--xp-poster-art": palette.bg, "--xp-poster-ink": palette.accent };
}

const { capability } = useMotionPreference();
const reduced = computed(() => capability.value.reduced);
const chapterIds = ["board-hero", "board-pending", "board-stats", "board-candidates", "board-process"];
const chapters = [
  { id: "board-hero", label: "当前提案" },
  { id: "board-pending", label: "下一步" },
  { id: "board-stats", label: "方案指标" },
  { id: "board-candidates", label: "候选长廊" },
  { id: "board-process", label: "协商流程" },
];
const { state, goToChapter } = useScrollChoreography({ sectionIds: chapterIds, reduced });

function jumpChapter(chapterId: string) {
  const index = chapterIds.indexOf(chapterId);
  if (index >= 0) goToChapter(index);
}

// 费用数字滚动：新组合出现时从旧值缓动到新值；reduced-motion 直接落位。
// 单一动画句柄：新目标到达先取消进行中的动画，避免竞态跳变。
const animatedCost = ref<number | null>(null);
let costRaf = 0;
watch(
  () => pub.value?.recommendation?.total_cost_cents ?? null,
  (target) => {
    if (target == null) {
      cancelAnimationFrame(costRaf);
      costRaf = 0;
      animatedCost.value = null;
      return;
    }
    if (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      cancelAnimationFrame(costRaf);
      costRaf = 0;
      animatedCost.value = target;
      return;
    }
    cancelAnimationFrame(costRaf);
    const from = animatedCost.value ?? 0;
    const start = performance.now();
    const duration = 700;
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      animatedCost.value = Math.round(from + (target - from) * eased);
      if (progress < 1) {
        costRaf = requestAnimationFrame(step);
      } else {
        costRaf = 0;
      }
    };
    costRaf = requestAnimationFrame(step);
  },
  { immediate: true },
);
onUnmounted(() => cancelAnimationFrame(costRaf));

const answeredCurrent = computed(() => {
  const round = pub.value?.round_no;
  if (round === undefined) return false;
  return history.value.some((entry) => entry.round_no === round && entry.answer !== null);
});

const progressIndex = computed(() => {
  const status = pub.value?.status;
  if (!status) return 0;
  if (
    ["ASKING", "ANSWERING", "CLOSING", "COMPUTING", "UPDATING"].includes(status)
  ) {
    return 1;
  }
  if (["PRIVATE_CONFIRM", "BEST_EFFORT", "CONCERN_COLLECTING"].includes(status)) {
    return 2;
  }
  if (["FINALIZED", "CLOSED_WITH_CONCERN", "CLOSED_UNCONFIRMED"].includes(status)) {
    return 3;
  }
  return 0;
});

const progressSteps = computed(() => [
  {
    name: "确认底线",
    desc:
      pub.value?.status === "COLLECTING_BOTTOMLINE"
        ? "正在收集，仅供本人确认"
        : "已按成员确认的条件执行",
  },
  {
    name: "独立作答",
    desc:
      progressIndex.value === 1
        ? `第 ${pub.value?.round_no ?? 1} 轮进行中`
        : progressIndex.value > 1
          ? "本轮已完成"
          : "等待可行性检查",
  },
  {
    name: "私下确认",
    desc: progressIndex.value === 2 ? "等待成员明确表态" : "稳定不等于同意",
  },
  {
    name: "公布结果",
    desc: progressIndex.value === 3 ? "已形成结束状态" : "全员确认后完成",
  },
]);

const stageActive = computed(() => {
  const status = pub.value?.status;
  return !!status && !TERMINAL_STATUSES.has(status);
});

interface NextAction {
  title: string;
  text: string;
  label?: string;
  to?: string;
  kind?: "" | "amber" | "red";
  icon: string;
}

const nextAction = computed<NextAction | null>(() => {
  const p = pub.value;
  if (!p) return null;
  if (!invited.value) {
    return {
      title: "用你的独立邀请进入",
      text: "公共进度仅本协商成员可见，请使用自己的成员身份进入。",
      label: "使用邀请链接加入",
      to: "/",
      icon: "link",
    };
  }

  const base = `/n/${id}`;
  switch (p.status) {
    case "COLLECTING_BOTTOMLINE":
      if (me.value?.bottomline_status === "pending") {
        return {
          title: "先确认你的参与底线",
          text: "区分整组避开与仅自己不参与；确认后其他人看不到你的私人条件。",
          label: "确认我的底线",
          to: `${base}/me/bottomlines`,
          icon: "shield",
        };
      }
      return {
        title: "等待其他成员确认底线",
        text: "全员底线就绪后才会检查可行性并开始作答。",
        label: "查看我的底线",
        to: `${base}/me/bottomlines`,
        icon: "clock",
      };
    case "CHECKING_FEASIBILITY":
    case "CLOSING":
    case "COMPUTING":
    case "UPDATING":
      return {
        title: "正在计算当前方案",
        text: "计算完成后会更新公共组合；已经提交的条件和作答不会丢失。",
        icon: "clock",
      };
    case "INFEASIBLE":
      return {
        title: "当前条件下，暂时没有可行组合",
        text: isInitiator.value
          ? "可以调整公共预算、数量或结束协商。个人底线不会被自动放宽。"
          : "发起者会调整公共条件；你的个人底线会保留，不会被自动放宽。",
        label: isInitiator.value ? "调整公共条件" : "查看共同条件",
        to: `${base}/manage`,
        kind: "red",
        icon: "warning",
      };
    case "RETRY_OR_REVIEW":
      return {
        title: "计算暂未完成",
        text: "目前还不能判断条件是否有解。已确认的条件会保留，不会写为“无解”。",
        label: isInitiator.value ? "去重试计算" : "查看共同条件",
        to: `${base}/manage`,
        kind: "amber",
        icon: "retry",
      };
    case "ADJUSTING":
      return {
        title: "发起者正在调整公共条件",
        text: "调整后需要重新计算，旧版本的确认会失效。",
        label: isInitiator.value ? "去调整条件" : "查看当前条件",
        to: `${base}/manage`,
        kind: "amber",
        icon: "settings",
      };
    case "ASKING":
    case "ANSWERING":
      if (me.value?.question_batch && !answeredCurrent.value) {
        return {
          title: "轮到你，悄悄说说喜欢什么",
          text: `本轮只看 ${me.value.question_batch.items.length} 个候选。你的选择不会展示给其他成员。`,
          label: "私下作答",
          to: `${base}/me/answer`,
          icon: "edit",
        };
      }
      return {
        title: answeredCurrent.value ? "你的选择已收到，等待本轮结束" : "等待本轮题目",
        text: "本轮收齐后，发起者会关闭本轮并更新组合。",
        label: "查看我的选择",
        to: `${base}/me/history`,
        icon: "clock",
      };
    case "PRIVATE_CONFIRM":
    case "BEST_EFFORT":
      if (!me.value?.confirmation) {
        return {
          title: p.recommendation?.requires_attribute_confirmation
            ? "当前方案仍有属性事实待核实"
            : p.status === "BEST_EFFORT"
              ? p.recommendation?.stopping_reason === "NO_NEW_QUESTIONS"
                ? "没有新的可作答题，当前方案仍待确认"
                : "已到轮数上限，当前方案仍待确认"
              : "方案连续两轮未变，请你私下确认",
          text: p.recommendation?.requires_attribute_confirmation
            ? "暂定可行不等于可以定案；发起者核实属性后会生成新版本。"
            : "稳定不等于同意。你的确认只针对当前版本，也可以先提出顾虑。",
          label: "查看并私下确认",
          to: `${base}/me/confirm`,
          kind: p.status === "BEST_EFFORT" ? "amber" : "",
          icon: "shield",
        };
      }
      return {
        title: "你已确认，等待其余成员",
        text: "每个人都明确接受后，协商才会完成。",
        label: "查看我的确认",
        to: `${base}/me/confirm`,
        icon: "check",
      };
    case "CONCERN_COLLECTING":
      return isInitiator.value
        ? {
            title: "有成员提交了补充顾虑",
            text: "仅显示明确告知会交给你的本次内容，不附带成员身份与历史回答。",
            label: "处理补充顾虑",
            to: `${base}/manage`,
            kind: "amber",
            icon: "chat",
          }
        : {
            title: "你的顾虑已提交，等待发起者处理",
            text: "发起者会决定继续协商，或保留异议结束。",
            label: "查看我的记录",
            to: `${base}/me/history`,
            kind: "amber",
            icon: "chat",
          };
    case "FINALIZED":
      return {
        title: "大家都明确接受了这份方案",
        text: "当前参与成员针对同一版本完成确认，可以查看最终方案。",
        label: "查看最终方案",
        to: `${base}/result`,
        icon: "check",
      };
    case "CLOSED_WITH_CONCERN":
      return {
        title: "协商已结束，存在未解决顾虑",
        text: "当前组合与异议记录会被保留，这次结果不代表全员同意。",
        label: "查看结束记录",
        to: `${base}/result`,
        kind: "amber",
        icon: "info",
      };
    case "CLOSED_UNCONFIRMED":
      return {
        title: "协商已结束，未获全员确认",
        text: "结果按结束状态记录，不标记为全员同意。",
        label: "查看结束记录",
        to: `${base}/result`,
        kind: "red",
        icon: "info",
      };
    default:
      return {
        title: statusLabel(p.status),
        text: "请查看当前协商进度。",
        icon: "info",
      };
  }
});

const pendingReasonText = computed(() => {
  const p = pub.value;
  if (!p) return "";
  if (p.status === "INFEASIBLE") return "当前条件冲突，暂不展示可执行方案。";
  if (p.status === "RETRY_OR_REVIEW") return "计算尚未完成，暂不展示可执行方案。";
  if (p.recommendation) return "组合随每轮作答自动更新；暂未入选不等于淘汰。";
  switch (p.recommendation_pending_reason) {
    case "collecting":
      return "等待成员确认底线或完成本轮作答，再生成推荐组合。";
    case "computing":
      return "方案计算中，完成后会自动更新。";
    case "no_preference_evidence":
      return "还没有足够的偏好证据，先完成你的本轮作答。";
    default:
      return "当前没有可对外展示的推荐组合。";
  }
});



// 活动态自动轮询：封轮计算完成、他人作答/确认后，页面无需手动刷新

async function closeRound() {
  if (!pub.value || !token.value || busy.value) return;
  try {
    await showConfirmDialog({
      title: "结束本轮并计算",
      message: "关闭后本轮不再接收作答，应用会按已确认条件与当前偏好计算新组合。",
      confirmButtonText: "结束并计算",
    });
  } catch {
    return;
  }
  busy.value = true;
  try {
    const result = await api.closeRound(id, pub.value.round_no, token.value);
    showToast(result.message || "本轮已处理");
    await refresh();
  } catch (err) {
    showToast(errorMessage(err));
  } finally {
    busy.value = false;
  }
}

onMounted(() => {
  void refresh();
  polling.start();
});
</script>

<template>
  <div v-if="loading" class="xp-page xp-board-state">
    <span class="xp-kicker">READING THE ROOM</span>
    <p class="xp-lede xp-mt-16">正在读取协商状态…</p>
  </div>

  <div v-else-if="error && !pub" class="xp-page xp-board-state">
    <div class="xp-empty-icon"><AppIcon name="warning" :size="22" /></div>
    <h3>暂时无法读取协商</h3>
    <p class="xp-hint">{{ error }}</p>
    <div class="xp-actions xp-mt-16">
      <button type="button" class="xp-btn" @click="refresh">重试</button>
      <router-link to="/" class="xp-btn xp-btn--ghost">返回首页</router-link>
    </div>
  </div>

  <div v-else-if="pub" class="xp-page xp-board">
    <XpChapterRail :chapters="chapters" :active-id="state.activeId" @jump="jumpChapter" />
    <div class="xp-board-line">
      <span>{{ pub.title }} · ROUND {{ pub.round_no }}/{{ pub.conditions.round_limit }}</span>
      <span v-if="stageActive" class="xp-live-line"><i />{{ statusLabel(pub.status) }}</span>
      <span v-else class="xp-tag">{{ statusLabel(pub.status) }}</span>
      <button v-if="canCloseRound" type="button" class="xp-btn xp-btn--small" :disabled="busy" @click="closeRound">
        <AppIcon name="retry" :size="12" />{{ busy ? "处理中…" : "结束本轮并计算" }}
      </button>
    </div>

    <section id="board-hero" data-chapter-id="board-hero" class="xp-board-hero">
      <span class="xp-kicker">THE TABLE / {{ pub.round_no === 1 ? "FIRST PROPOSAL" : "LIVE PROPOSAL" }}</span>
      <h1>{{ pub.status === "FINALIZED" ? voice.finalTitle : voice.proposalTitle }}</h1>
      <p>{{ pendingReasonText }}</p>
    </section>

    <section v-if="nextAction" data-chapter-id="board-pending" class="xp-callout" :class="nextAction.kind">
      <div class="xp-callout-icon"><AppIcon :name="nextAction.icon" :size="18" /></div>
      <div>
        <h3>{{ nextAction.title }}</h3>
        <p>{{ nextAction.text }}</p>
      </div>
      <router-link v-if="nextAction.to && nextAction.label" :to="nextAction.to" class="xp-btn" :class="nextAction.kind === 'red' ? 'xp-btn--danger' : nextAction.kind === 'amber' ? 'xp-btn--soft' : ''">
        {{ nextAction.label }} <span>↗</span>
      </router-link>
    </section>

    <PendingAttributeChecks v-if="invited && me && me.pending_attribute_checks.length" :checks="me.pending_attribute_checks" :candidates="pub.candidates" />

    <section id="board-stats" data-chapter-id="board-stats" class="xp-board-stats">
      <div class="xp-board-stat xp-board-stat--hero">
        <span class="xp-label">COMBINATION COST</span>
        <strong><template v-if="recommendation">{{ yuan(animatedCost ?? recommendation.total_cost_cents) }}</template><template v-else>—</template><small>/ ¥{{ yuan(pub.conditions.budget_cents) }}</small></strong>
        <span v-if="remaining !== null" class="xp-mint-text">预算内，余 ¥{{ yuan(remaining) }}</span>
      </div>
      <div class="xp-board-stat">
        <span class="xp-label">SELECTED</span>
        <strong>{{ recommendation ? recommendation.candidate_ids.length : "—" }}<small>/ {{ pub.conditions.exact_count }} 项</small></strong>
      </div>
      <div class="xp-board-stat">
        <span class="xp-label">ROUND</span>
        <strong>{{ pub.round_no }}<small>/ {{ pub.conditions.round_limit }}</small></strong>
      </div>
    </section>

    <section id="board-candidates" data-chapter-id="board-candidates" class="xp-rail-zone xp-section">
      <div class="xp-section-head xp-rail-head">
        <div>
          <span class="xp-kicker">THE CANDIDATE INDEX</span>
          <h2 class="xp-mt-8">候选长廊</h2>
        </div>
        <div class="xp-rail-tabs">
          <button type="button" :class="{ active: tab === 'recommended' }" @click="tab = 'recommended'">当前推荐 {{ recommendedCandidates.length }}</button>
          <button type="button" :class="{ active: tab === 'all' }" @click="tab = 'all'">全部 {{ pub.candidates.length }}</button>
        </div>
      </div>

      <XpCardDeck
        v-if="visibleCandidates.length"
        class="xp-board-deck"
        :items="deckItems"
        :reduced="reduced"
        :max-cards="6"
        label="候选长廊"
      >
        <template #card="{ item, isFront }">
          <article
            v-if="isFront"
            class="xp-poster xp-poster--deck"
            :class="{ rec: recommendedIds.has(item.cardKey) }"
            :style="posterStyle(item.cardKey)"
          >
            <span class="xp-poster-art">
              <span class="xp-poster-glyph">
                <AppIcon :name="iconForCategory(item.candidate.category, item.candidate.name)" :size="28" />
              </span>
              <span v-if="recommendedIds.has(item.cardKey)" class="xp-poster-flag">推荐</span>
            </span>
            <div class="xp-poster-body">
              <span class="xp-dish-category">{{ item.candidate.category }}</span>
              <strong>{{ item.candidate.name }}</strong>
              <AttributeChips :attributes="item.candidate.attributes" compact :max="2" />
              <div class="xp-poster-foot">
                <span class="xp-dish-price">{{ yuan(item.candidate.cost_cents) }}</span>
                <span class="xp-label">{{ recommendedIds.has(item.cardKey) ? "IN PLAN" : "CANDIDATE" }}</span>
              </div>
            </div>
          </article>
          <div v-else class="xp-board-card-back">
            <span class="xp-board-card-kicker">
              {{ recommendedIds.has(item.cardKey) ? "IN CURRENT PLAN" : "CANDIDATE DETAIL" }}
            </span>
            <h3>{{ item.candidate.name }}</h3>
            <p class="xp-board-card-meta">{{ item.candidate.category }} · {{ yuan(item.candidate.cost_cents) }}</p>
            <AttributeChips :attributes="item.candidate.attributes" show-source dark />
            <p class="xp-board-card-note">
              三态属性是公共事实：未知不会被当作「不含」。本卡不含任何成员的个人回答、理由或底线来源。
            </p>
          </div>
        </template>
      </XpCardDeck>
      <div v-else class="xp-empty">
        <h3>暂时没有可展示的推荐</h3>
        <p>{{ pendingReasonText }}</p>
      </div>
    </section>

    <section id="board-process" data-chapter-id="board-process" class="xp-timeline-zone xp-section">
      <div class="xp-section-head">
        <div><span class="xp-kicker">THE PROCESS</span><h2 class="xp-mt-8">从底线到共同方案</h2></div>
        <span class="xp-count">STEP {{ progressIndex + 1 }} / 4</span>
      </div>
      <div class="xp-timeline">
        <div v-for="(step, index) in progressSteps" :key="step.name" class="xp-timeline-item" :class="{ done: index < progressIndex, now: index === progressIndex }">
          <span class="xp-timeline-dot" />
          <div><strong>{{ step.name }}</strong><p>{{ step.desc }}</p></div>
        </div>
      </div>
    </section>

    <div class="xp-board-chips">
      <span class="xp-chip">预算 <b>¥{{ yuan(pub.conditions.budget_cents) }}</b></span>
      <span class="xp-chip">恰选 <b>{{ pub.conditions.exact_count }} 项</b></span>
      <span class="xp-chip">小组 <b>{{ pub.conditions.member_count }} 人</b></span>
      <span class="xp-chip">轮数上限 <b>{{ pub.conditions.round_limit }}</b></span>
      <span v-for="(limit, category) in pub.conditions.category_limits" :key="category" class="xp-chip">{{ category }}上限 <b>{{ limit }}</b></span>
      <span class="xp-chip">条件版本 <b>V{{ pub.conditions.condition_version }}</b></span>
    </div>

    <footer class="xp-board-foot">
      <span>暂未入选不等于淘汰；未评价也不代表不喜欢。后续回答仍可能让组合变化。</span>
      <span v-if="recommendation">PROPOSAL V{{ recommendation.result_version }}</span>
    </footer>
  </div>
</template>
<style scoped>
.xp-poster--deck {
  min-height: 330px;
  border-radius: 12px;
  background: rgba(33, 28, 23, 0.035);
}

.xp-poster--deck:hover {
  transform: none;
}

.xp-poster--deck .xp-poster-art {
  height: 142px;
  margin: 9px 9px 0;
  border-radius: 8px;
}

.xp-poster--deck .xp-poster-glyph {
  width: 58px;
  height: 58px;
}

.xp-poster--deck .xp-poster-body {
  padding: 14px 16px 16px;
}

.xp-poster--deck .xp-poster-body strong {
  font-size: 17px;
}

.xp-board-card-back {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 330px;
}

.xp-board-card-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.xp-board-card-back h3 {
  margin: 0;
  color: var(--xp-ink-strong);
  font-size: 22px;
  font-weight: 400;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.xp-board-card-meta {
  margin: 0;
  color: var(--xp-muted);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.xp-board-card-back .xp-attr-row {
  margin-top: 4px;
}

.xp-board-card-note {
  margin: auto 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--xp-line);
  color: var(--xp-faint);
  font-size: 12px;
  line-height: 1.8;
}

@media (max-width: 640px) {
  .xp-poster--deck,
  .xp-board-card-back {
    min-height: 300px;
  }

  .xp-poster--deck .xp-poster-art {
    height: 128px;
  }
}
</style>