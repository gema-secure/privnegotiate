<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { showConfirmDialog, showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import MessageBubble from "../components/MessageBubble.vue";
import { api, errorMessage } from "../api";
import { statusLabel, yuan } from "../format";
import { TERMINAL_STATUSES } from "../polling";
import { deriveMessages } from "../chat/derive";
import { useNegotiationState } from "../useNegotiationState";
import { requestId } from "../requestId";

const route = useRoute();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, invited, isInitiator, canCloseRound, refresh, polling } = useNegotiationState(id, { history: true });

const busy = ref(false);


const messages = computed(() =>
  pub.value ? deriveMessages(pub.value, me.value, history.value) : [],
);

/* ---------- 渲染性能：窗口化 + 滚动不劫持 ---------- */
// 长对话只挂载最近 WINDOW 条；更早的消息按需展开
const WINDOW_SIZE = 40;
const visibleCount = ref(WINDOW_SIZE);
const visibleMessages = computed(() => {
  const all = messages.value;
  return all.length > visibleCount.value
    ? all.slice(all.length - visibleCount.value)
    : all;
});
const hiddenCount = computed(() =>
  Math.max(0, messages.value.length - visibleCount.value),
);

const threadEl = ref<HTMLElement | null>(null);
const nearBottom = ref(true);
const unseenCount = ref(0);
let didInitialScroll = false;

function distanceFromBottom(): number {
  const el = threadEl.value;
  if (!el) return 0;
  return el.scrollHeight - el.scrollTop - el.clientHeight;
}

function scrollToBottom() {
  threadEl.value?.scrollTo({ top: threadEl.value.scrollHeight });
  unseenCount.value = 0;
  nearBottom.value = true;
}

function onThreadScroll() {
  const el = threadEl.value;
  if (!el) return;
  nearBottom.value = distanceFromBottom() <= 140;
  if (nearBottom.value) unseenCount.value = 0;
}

/* 新消息到达：贴近底部才自动滚，否则累计未读并显示回底按钮 */
watch(
  () => messages.value[messages.value.length - 1]?.id,
  async () => {
    await nextTick();
    if (!threadEl.value) return;
    if (!didInitialScroll) {
      didInitialScroll = true;
      scrollToBottom();
      return;
    }
    const wasNear = nearBottom.value || distanceFromBottom() <= 140;
    if (wasNear) {
      scrollToBottom();
    } else {
      unseenCount.value += 1;
    }
  },
);

/* ---------- 应答状态机 ---------- */
type AnswerStep = "multi" | "top";
const answerStep = ref<AnswerStep>("multi");
const picked = ref<string[]>([]);
const topPick = ref<string | null>(null);
const skipped = ref(false);
let pendingRequestId = "";

const batchItems = computed(() => me.value?.question_batch?.items ?? []);
const needAnswer = computed(
  () =>
    !!me.value &&
    !!me.value.question_batch &&
    ["ASKING", "ANSWERING"].includes(pub.value?.status ?? "") &&
    !history.value.some(
      (entry) => entry.round_no === pub.value?.round_no && entry.answer !== null,
    ),
);
const needBottomline = computed(
  () => !!me.value && me.value.bottomline_status === "pending",
);
const needConfirm = computed(
  () =>
    !!me.value &&
    !me.value.confirmation &&
    !!pub.value &&
    ["PRIVATE_CONFIRM", "BEST_EFFORT"].includes(pub.value.status),
);
const myConfirmed = computed(() => me.value?.confirmation?.decision ?? null);

function resetAnswer() {
  answerStep.value = "multi";
  picked.value = [];
  topPick.value = null;
  skipped.value = false;
  pendingRequestId = "";
}

function togglePick(candidateId: string) {
  pendingRequestId = "";
  const index = picked.value.indexOf(candidateId);
  if (index >= 0) {
    picked.value = picked.value.filter((item) => item !== candidateId);
    if (topPick.value === candidateId) topPick.value = null;
  } else {
    picked.value = [...picked.value, candidateId];
  }
}

function chooseSkip(mode: "none" | "skip") {
  pendingRequestId = "";
  picked.value = [];
  topPick.value = null;
  skipped.value = true;
  void submitAnswer(mode);
}

async function submitAnswer(mode: "explicit" | "none" | "skip") {
  const batch = me.value?.question_batch;
  if (!batch || !token.value || busy.value) return;
  if (mode === "explicit" && picked.value.length === 0) {
    showToast("先点选能接受的候选，或选择「都不接受/跳过」");
    return;
  }
  if (mode === "explicit" && !topPick.value) {
    showToast("再选一个本轮最想要的");
    return;
  }
  busy.value = true;
  try {
    const payload = {
      question_batch_id: batch.question_batch_id,
      request_id: pendingRequestId || (pendingRequestId = requestId()),
      mode: mode === "skip" ? ("skip" as const) : ("explicit" as const),
      evaluated_ids: mode === "skip" ? [] : batchItems.value.map((item) => item.candidate_id),
      acceptable_ids: mode === "explicit" ? picked.value : [],
      top_id: mode === "explicit" ? topPick.value : null,
      reason: null,
    };
    await api.submitAnswer(id, token.value, payload);
    pendingRequestId = "";
    resetAnswer();
    await refresh();
  } catch (err) {
    showToast(errorMessage(err));
  } finally {
    busy.value = false;
  }
}

async function acceptProposal() {
  const recommendation = pub.value?.recommendation;
  if (!recommendation || !me.value || !token.value || busy.value) return;
  try {
    await showConfirmDialog({
      title: "接受这一版",
      message: "你的确认只针对当前版本；之后条件或组合变化需要重新确认。",
      confirmButtonText: "我接受",
    });
  } catch {
    return;
  }
  busy.value = true;
  try {
    await api.confirmResult(id, recommendation.result_version, token.value, {
      decision_config_version: me.value.decision_config_version,
      accept: true,
      reason: null,
    });
    showToast("已确认接受当前版本");
    await refresh();
  } catch (err) {
    showToast(errorMessage(err));
    await refresh();
  } finally {
    busy.value = false;
  }
}

async function closeRoundFromChat() {
  if (!pub.value || !token.value || busy.value) return;
  try {
    await showConfirmDialog({
      title: "结束本轮并计算",
      message: "关闭后本轮不再接收作答，我会按已确认条件与当前偏好计算新组合。",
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

/* ---------- 数据与轮询 ---------- */


const liveStatus = computed(() => {
  const status = pub.value?.status;
  return !!status && !TERMINAL_STATUSES.has(status);
});

onMounted(() => {
  void refresh();
  polling.start();
});
</script>

<template>
  <div v-if="loading" class="xp-page xp-chat-state">
    <span class="xp-kicker">ENTERING THE ROOM</span>
    <p class="xp-lede xp-mt-16">正在进入对话…</p>
  </div>

  <div v-else-if="error && !pub" class="xp-page xp-chat-state">
    <div class="xp-empty-icon"><AppIcon name="warning" :size="22" /></div>
    <h3>暂时无法进入对话</h3>
    <p class="xp-hint">{{ error }}</p>
    <button type="button" class="xp-btn xp-mt-16" @click="refresh">重试</button>
  </div>

  <div v-else-if="pub" class="xp-chat">
    <header class="xp-chat-head">
      <div class="xp-chat-mark">议</div>
      <div class="xp-chat-id">
        <span class="xp-kicker">PRIVATE ROOM</span>
        <h1>小议 · {{ pub.title }}</h1>
        <div class="xp-chat-status">
          <span v-if="liveStatus" class="xp-live" />
          {{ statusLabel(pub.status) }} · 第 {{ pub.round_no }}/{{ pub.conditions.round_limit }} 轮
        </div>
      </div>
      <router-link :to="`/n/${id}/board`" class="xp-chat-board">
        完整看板 <span>↗</span>
      </router-link>
    </header>

    <div ref="threadEl" class="xp-thread" aria-live="polite" @scroll.passive="onThreadScroll">
      <div class="xp-thread-rule">
        <span>PRIVATE CONVERSATION</span>
        <span>只有你和小议可见</span>
      </div>

      <button v-if="hiddenCount > 0" type="button" class="xp-thread-more" @click="visibleCount += WINDOW_SIZE">
        展开更早的 {{ hiddenCount }} 条
      </button>

      <MessageBubble v-for="message in visibleMessages" :key="message.id" :message="message" />
    </div>

    <button v-if="unseenCount > 0 && !nearBottom" type="button" class="xp-unseen" @click="scrollToBottom">
      <AppIcon name="arrow" :size="13" style="transform: rotate(90deg)" />
      {{ unseenCount }} 条新消息
    </button>

    <router-link
      v-if="invited && me && me.pending_attribute_checks.length"
      :to="`/n/${id}/board`"
      class="xp-attr-alert"
    >
      <AppIcon name="warning" :size="13" />
      <span>
        <b>{{ me.pending_attribute_checks.length }} 项属性待确认</b>
        替代要求里有候选的属性未知，未知不会被算作满足；看板中有逐项说明。
      </span>
      <span>↗</span>
    </router-link>

    <div class="xp-dock">
      <template v-if="!invited">
        <div class="xp-dock-q"><AppIcon name="lock" :size="13" /> 公共进度仅成员可见</div>
        <div class="xp-chips">
          <router-link to="/#join" class="xp-chip">使用邀请链接加入</router-link>
        </div>
        <p class="xp-dock-hint">加入后小议会私下向你提问，成员之间互相看不到回答。</p>
      </template>

      <template v-else-if="needBottomline">
        <div class="xp-dock-q"><AppIcon name="shield" :size="13" /> 小议需要先和你确认底线</div>
        <div class="xp-chips">
          <router-link :to="`/n/${id}/me/bottomlines`" class="xp-chip">去确认我的底线</router-link>
        </div>
      </template>

      <template v-else-if="needAnswer && answerStep === 'multi'">
        <div class="xp-dock-q">
          <span class="xp-step-tag">第 1 步 · 多选</span>
          哪些你能接受？已选 {{ picked.length }} 项
        </div>
        <div class="xp-chips">
          <button
            v-for="item in batchItems"
            :key="item.candidate_id"
            type="button"
            class="xp-chip"
            :class="{ on: picked.includes(item.candidate_id) }"
            @click="togglePick(item.candidate_id)"
          >
            {{ item.name }} <span>¥{{ yuan(item.cost_cents) }}</span>
          </button>
        </div>
        <div class="xp-dock-actions">
          <button type="button" class="xp-chip" :disabled="busy" @click="chooseSkip('none')">这些都不接受</button>
          <button type="button" class="xp-chip" :disabled="busy" @click="chooseSkip('skip')">本轮跳过</button>
          <span class="spacer" />
          <button type="button" class="xp-btn xp-btn--solid" :disabled="busy || picked.length === 0" @click="answerStep = 'top'">
            下一步 <AppIcon name="arrow" :size="14" />
          </button>
        </div>
      </template>

      <template v-else-if="needAnswer && answerStep === 'top'">
        <div class="xp-dock-q">
          <span class="xp-step-tag">第 2 步 · 单选</span>
          这些里最想要哪个？
        </div>
        <div class="xp-chips">
          <button
            v-for="candidateId in picked"
            :key="candidateId"
            type="button"
            class="xp-chip"
            :class="{ 'star-on': topPick === candidateId }"
            @click="topPick = candidateId"
          >
            ★ {{ batchItems.find((item) => item.candidate_id === candidateId)?.name }}
          </button>
        </div>
        <div class="xp-dock-actions">
          <button type="button" class="xp-chip" @click="answerStep = 'multi'">返回修改</button>
          <span class="spacer" />
          <button type="button" class="xp-btn xp-btn--solid" :disabled="busy || !topPick" @click="submitAnswer('explicit')">
            {{ busy ? "发送中…" : "发送给小议" }} <AppIcon name="arrow" :size="14" />
          </button>
        </div>
      </template>

      <template v-else-if="needConfirm">
        <div class="xp-dock-q"><AppIcon name="shield" :size="13" /> 小议需要你的明确态度</div>
        <div class="xp-chips">
          <button type="button" class="xp-chip star-on" :disabled="busy" @click="acceptProposal">✓ 接受这一版</button>
          <router-link :to="`/n/${id}/me/concern`" class="xp-chip">有顾虑要说</router-link>
        </div>
        <p class="xp-dock-hint">稳定不等于同意；确认只针对当前版本。</p>
      </template>

      <template v-else-if="myConfirmed">
        <p class="xp-dock-hint">
          你已{{ myConfirmed === "accept" ? "接受" : "提出顾虑" }}，正在等其他成员表态；页面会自动更新。
        </p>
      </template>

      <template v-else>
        <p class="xp-dock-hint">对话会随协商进展自动更新，无需手动刷新。</p>
      </template>

      <div v-if="canCloseRound" class="xp-dock-actions xp-dock-close">
        <span class="xp-dock-hint">成员都答完即可结束本轮计算</span>
        <button type="button" class="xp-chip" :disabled="busy" @click="closeRoundFromChat">
          <AppIcon name="retry" :size="13" /> 结束本轮并计算
        </button>
      </div>
    </div>
  </div>
</template>