<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import AttributeChips from "../components/AttributeChips.vue";
import CandidateCard from "../components/CandidateCard.vue";
import XpCardDeck from "../components/deck/XpCardDeck.vue";
import XpPageState from "../components/XpPageState.vue";
import XpPrivateBadge from "../components/XpPrivateBadge.vue";
import { useMotionPreference } from "../composables/useMotionPreference";
import { api, errorMessage } from "../api";
import { requestId, shortDate, yuan } from "../format";
import { useNegotiationState } from "../useNegotiationState";
import type { AnswerPayload, Candidate } from "../types";
import type { XpCardDeckItem } from "../components/deck/types";

const route = useRoute();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, isInitiator, polling, refresh: refreshState } = useNegotiationState(id, { history: true });

const submitting = ref(false);

const accepted = ref<string[]>([]);
const top = ref<string | null>(null);
const mode = ref<"explicit" | "none" | "skip">("explicit");
const reason = ref("");
let pendingRequestId = "";

const batch = computed(() => me.value?.question_batch ?? null);
const currentEntry = computed(() =>
  history.value.find((entry) => entry.round_no === me.value?.round_no),
);
const answered = computed(() => currentEntry.value?.answer != null);
const canAnswer = computed(
  () =>
    !!batch.value &&
    !answered.value &&
    !!me.value &&
    ["ASKING", "ANSWERING"].includes(me.value.status),
);

const acceptedNames = computed(() =>
  (currentEntry.value?.answer?.acceptable_ids ?? []).map(candidateName),
);
const topName = computed(() => {
  const topId = currentEntry.value?.answer?.top_id;
  return topId ? candidateName(topId) : "";
});

/* ---------- 追问措辞来源（只影响表达，不改变题目与候选） ---------- */
const wordingMode = ref<"auto" | "template">("auto");
const wordingSwitching = ref(false);

const WORDING_REASON: Record<string, string> = {
  llm_disabled: "AI 文本能力未启用",
  llm_unavailable: "AI 服务暂时不可用",
  llm_bad_output: "AI 输出不合规",
  empty_input: "输入为空",
  no_valid_proposals: "没有可用措辞",
};

const wordingLabel = computed(() => {
  const source = batch.value?.wording_source;
  if (source === "llm") return "AI 措辞";
  if (batch.value?.wording_degraded) return "模板措辞 · AI 不可用";
  if (source === "template") return "固定模板措辞";
  return "模板措辞";
});

const wordingReasonText = computed(() => {
  const reason = batch.value?.wording_degraded_reason;
  return reason ? WORDING_REASON[reason] ?? reason : "";
});

async function useTemplateWording() {
  if (!token.value || wordingMode.value === "template" || wordingSwitching.value) return;
  wordingSwitching.value = true;
  try {
    me.value = await api.myState(id, token.value, "template");
    wordingMode.value = "template";
    showToast("已改用固定模板措辞");
  } catch (err) {
    showToast(errorMessage(err));
  } finally {
    wordingSwitching.value = false;
  }
}

const storyItems = computed(() => batch.value?.items ?? []);

interface AnswerDeckItem extends XpCardDeckItem {
  candidate: Candidate;
}

const deckItems = computed<AnswerDeckItem[]>(() =>
  storyItems.value.map((candidate) => ({
    cardKey: candidate.candidate_id,
    title: candidate.name,
    candidate,
  })),
);

const { capability } = useMotionPreference();
const reduced = computed(() => capability.value.reduced);

function candidateName(candidateId: string): string {
  return (
    pub.value?.candidates.find((item) => item.candidate_id === candidateId)?.name ??
    batch.value?.items.find((item) => item.candidate_id === candidateId)?.name ??
    candidateId
  );
}

function toggleAccept(candidateId: string) {
  pendingRequestId = "";
  mode.value = "explicit";
  if (accepted.value.includes(candidateId)) {
    accepted.value = accepted.value.filter((item) => item !== candidateId);
    if (top.value === candidateId) top.value = null;
  } else {
    accepted.value = [...accepted.value, candidateId];
  }
}

function chooseTop(candidateId: string) {
  pendingRequestId = "";
  if (!accepted.value.includes(candidateId)) return;
  top.value = candidateId;
}

function chooseMode(next: "none" | "skip") {
  pendingRequestId = "";
  mode.value = next;
  accepted.value = [];
  top.value = null;
}

function goToSummary() {
  document.getElementById("answer-summary")?.scrollIntoView({
    behavior: reduced.value ? "instant" : "smooth",
    block: "center",
  });
}

async function refresh() {
  await refreshState();

}

async function submit() {
  if (!me.value || !batch.value || !token.value || submitting.value) return;
  error.value = "";
  if (mode.value === "explicit" && accepted.value.length === 0) {
    error.value = "请勾选至少一个能接受的候选，或选择「都不接受 / 暂时跳过」。";
    goToSummary();
    return;
  }
  if (mode.value === "explicit" && accepted.value.length > 0 && !top.value) {
    error.value = "请从能接受的选项中选出本轮最想要的一个。";
    goToSummary();
    return;
  }

  const displayed = batch.value.items.map((item) => item.candidate_id);
  const payload: AnswerPayload = {
    question_batch_id: batch.value.question_batch_id,
    request_id: pendingRequestId || (pendingRequestId = requestId()),
    mode: mode.value === "skip" ? "skip" : "explicit",
    evaluated_ids: mode.value === "skip" ? [] : displayed,
    acceptable_ids: mode.value === "explicit" ? accepted.value : [],
    top_id: mode.value === "explicit" ? top.value : null,
    reason: reason.value.trim() || null,
  };

  submitting.value = true;
  try {
    const result = await api.submitAnswer(id, token.value, payload);
    pendingRequestId = "";
    showToast(result.duplicate ? "已提交过相同回答，显示原回执" : "选择已提交，个人回答不会公开");
    await refresh();
  } catch (err) {
    error.value = errorMessage(err);
    goToSummary();
  } finally {
    submitting.value = false;
  }
}

// 等待本轮被发起者关闭、新题目下发时自动更新

onMounted(() => {
  void refresh();
  polling.start();
});
</script>

<template>
  <XpPageState v-if="loading" state="loading" description="正在读取本轮题目…" />

  <XpPageState
    v-else-if="!token"
    state="unauth"
    description="请使用发起者发给你的邀请链接加入本次协商。"
    action-label="返回首页"
    action-to="/"
  />

  <XpPageState
    v-else-if="error && !me"
    state="error"
    :description="error"
    @retry="refresh"
  />

  <div v-else-if="me" class="xp-page xp-answer">
    <div class="xp-head">
      <XpPrivateBadge text="只有你和应用可见" />
      <h1 class="xp-title xp-mt-16">这一轮，悄悄告诉它<br /><em>你喜欢什么</em>。</h1>
      <p class="xp-lede xp-mt-16">一次看一个，横滑切换；点「能接受」再挑一个「最想要」。</p>
    </div>

    <section v-if="answered && currentEntry?.answer" class="xp-panel xp-answer-receipt">
      <div class="xp-panel-head">
        <div>
          <span class="xp-kicker">RECEIPT</span>
          <h2 class="xp-mt-8">本轮已提交</h2>
          <p>收到于 {{ shortDate(currentEntry.answer.accepted_at) }}。无需重复提交，也不用公开解释你的选择。</p>
        </div>
        <span class="xp-tag xp-tag--mint">第 {{ currentEntry.round_no }} 轮</span>
      </div>
      <div class="xp-review">
        <div class="xp-review-row">
          <span>作答方式</span>
          <strong>{{
            currentEntry.answer.mode === "skip"
              ? "本轮暂时跳过（未记录否定偏好）"
              : currentEntry.answer.acceptable_ids.length
                ? "明确评价"
                : "这些我都不接受"
          }}</strong>
        </div>
        <div class="xp-review-row"><span>能接受</span><strong>{{ acceptedNames.length ? acceptedNames.join("、") : "无" }}</strong></div>
        <div class="xp-review-row"><span>本轮最想要</span><strong>{{ topName || "未提供" }}</strong></div>
      </div>
      <div class="xp-form-actions">
        <p>你的回答仅本人和应用可见。</p>
        <div class="xp-actions">
          <router-link :to="`/n/${id}`" class="xp-btn">回到公共看板</router-link>
          <router-link :to="`/n/${id}/me/history`" class="xp-btn xp-btn--solid">查看我的选择链</router-link>
        </div>
      </div>
    </section>

    <section v-else-if="canAnswer && batch" class="xp-answer-stage">
      <div class="xp-between xp-wrap">
        <span class="xp-tag">第 {{ batch.round_no }} 轮 · {{ batch.items.length }} 个候选</span>
        <div class="xp-answer-dots" aria-hidden="true">
          <i
            v-for="item in storyItems"
            :key="item.candidate_id"
            :class="{ done: accepted.includes(item.candidate_id) }"
          />
        </div>
      </div>

      <div class="xp-nl xp-mt-16">
        <p class="xp-lede">{{ batch.prompt_text || "请针对本轮候选逐一作答；候选项与数量由服务端固定，措辞不影响题目。" }}</p>
        <div class="xp-actions xp-mt-12">
          <span class="xp-tag" :class="batch.wording_source === 'llm' ? 'xp-tag--mint' : ''">{{ wordingLabel }}</span>
          <button
            v-if="batch.wording_source === 'llm'"
            type="button"
            class="xp-btn xp-btn--small xp-btn--ghost"
            :disabled="wordingSwitching"
            @click="useTemplateWording"
          >
            {{ wordingSwitching ? "切换中…" : "改用固定模板措辞" }}
          </button>
        </div>
        <p v-if="batch.wording_degraded" class="xp-hint xp-mt-8">
          AI 措辞不可用{{ wordingReasonText ? `（${wordingReasonText}）` : "" }}，已使用固定模板。
        </p>
        <p class="xp-hint xp-mt-8">措辞只影响表达；题目、候选与问题预算均由确定性逻辑决定。</p>
      </div>

      <XpCardDeck
        class="xp-mt-16"
        :items="deckItems"
        :reduced="reduced"
        :max-cards="6"
        label="本轮候选卡组"
      >
        <template #card="{ item, isFront }">
          <CandidateCard
            v-if="isFront"
            :candidate="item.candidate"
            selectable
            :accepted="mode === 'explicit' && accepted.includes(item.cardKey)"
            :is-top="mode === 'explicit' && top === item.cardKey"
            @toggle="toggleAccept"
            @top="chooseTop"
          />
          <div v-else class="xp-answer-card-back">
            <span class="xp-answer-card-kicker">仅本人可见 · CANDIDATE</span>
            <h3>{{ item.candidate.name }}</h3>
            <p class="xp-answer-card-meta">{{ item.candidate.category }} · {{ yuan(item.candidate.cost_cents) }}</p>
            <AttributeChips :attributes="item.candidate.attributes" show-source dark />
            <p class="xp-answer-card-note">
              翻面只用于查看候选事实，不会改变你的选择。能接受与最想要请在卡片正面操作。
            </p>
          </div>
        </template>
      </XpCardDeck>

      <section id="answer-summary" class="xp-answer-summary xp-mt-16">
        <span class="xp-kicker">SUMMARY</span>
        <h3>汇总一下，再提交</h3>
        <p class="xp-hint">
          已接受 {{ mode === "explicit" ? accepted.length : 0 }} 项{{ top && mode === "explicit" ? `，最想要「${candidateName(top)}」` : "" }}。
        </p>
        <div class="xp-answer-modes">
          <label class="xp-check">
            <input type="radio" name="answer-mode" :checked="mode === 'none'" @change="chooseMode('none')" />
            这些我都不接受
          </label>
          <label class="xp-check">
            <input type="radio" name="answer-mode" :checked="mode === 'skip'" @change="chooseMode('skip')" />
            这轮暂时跳过
          </label>
        </div>
        <p class="xp-hint" style="font-size: 13px">跳过会保留“尚不了解”，不会被当成不喜欢。</p>
        <div class="xp-field">
          <label for="answer-reason">愿意多说一句吗？<span class="xp-muted"> 选填</span></label>
          <textarea
            id="answer-reason"
            v-model="reason"
            class="xp-textarea"
            maxlength="500"
            placeholder="比如：今晚想吃清淡一点。也可以什么都不写。"
            @input="pendingRequestId = ''"
          />
          <span class="xp-hint">理由只记入你的个人记录，不用于猜测你的动机。</span>
        </div>
      </section>

      <p class="xp-hint">左右滑动浏览卡组 · 右上角翻面查看候选详情，翻面不会改变选择。</p>

      <div class="xp-answer-actions">
        <span class="xp-answer-count">
          <b>{{ mode === "explicit" ? accepted.length : 0 }}</b>项可接受{{ top && mode === "explicit" ? " · 已选最想要" : "" }}
        </span>
        <div class="xp-actions">
          <button type="button" class="xp-btn" @click="goToSummary">查看汇总</button>
          <button type="button" class="xp-btn xp-btn--solid" :disabled="submitting" @click="submit">
            {{ submitting ? "正在提交…" : "提交我的选择" }}
            <AppIcon name="arrow" :size="16" />
          </button>
        </div>
      </div>

      <div v-if="error" class="xp-error xp-mt-16" role="alert">{{ error }}</div>
    </section>

    <XpPageState
      v-else
      state="empty"
      title="本轮暂时没有待答问题"
      :description="`当前状态为「${me.status}」。如果你已提交，无需重复作答；页面会在本轮结束后自动更新。`"
    >
      <router-link :to="`/n/${id}`" class="xp-btn">回到公共看板</router-link>
      <router-link :to="`/n/${id}/me/history`" class="xp-btn xp-btn--ghost">查看我的选择链</router-link>
    </XpPageState>
  </div>
</template>
<style scoped>
.xp-answer-card-back {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 330px;
}

.xp-answer-card-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.xp-answer-card-back h3 {
  margin: 0;
  color: var(--xp-ink-strong);
  font-size: 22px;
  font-weight: 400;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.xp-answer-card-meta {
  margin: 0;
  color: var(--xp-muted);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.xp-answer-card-back .xp-attr-row {
  margin-top: 4px;
}

.xp-answer-card-note {
  margin: auto 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--xp-line);
  color: var(--xp-faint);
  font-size: 12px;
  line-height: 1.8;
}

.xp-answer-summary {
  width: min(860px, 100%);
  margin-inline: auto;
}

@media (max-width: 640px) {
  .xp-answer-card-back {
    min-height: 300px;
  }

  .xp-answer-summary {
    width: 100%;
  }
}
</style>