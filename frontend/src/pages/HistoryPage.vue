<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import AppIcon from "../components/AppIcon.vue";
import ChoiceOrbit from "../components/ChoiceOrbit.vue";
import XpPageState from "../components/XpPageState.vue";
import XpPrivateBadge from "../components/XpPrivateBadge.vue";
import type { OrbitEntry } from "../experience/types";
import { api, errorMessage } from "../api";
import { shortDate, yuan } from "../format";
import { useNegotiationState } from "../useNegotiationState";


const route = useRoute();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, isInitiator, polling, refresh: refreshState } = useNegotiationState(id, { history: true, personal: false });


const entries = computed(() => [...history.value].sort((a, b) => b.round_no - a.round_no));
const visualHistory = ref(true);
const finalPlanNames = computed(() => pub.value && ['FINALIZED', 'CLOSED_WITH_CONCERN', 'CLOSED_UNCONFIRMED'].includes(pub.value.status) ? (pub.value.recommendation?.candidate_ids ?? []).map(candidateName) : []);
const finalPlanDetails = computed(() => finalPlanNames.value.map((_, index) => {
  const candidateId = pub.value?.recommendation?.candidate_ids[index];
  const candidate = pub.value?.candidates.find(item => item.candidate_id === candidateId);
  return candidate ? `${candidate.category} · ¥${yuan(candidate.cost_cents)}` : '共同方案 · 公开项目';
}));
const finalPlanStatus = computed(() => pub.value?.status === 'FINALIZED' ? '当前参与成员已确认。原始选择仍仅本人可见。' : pub.value?.status === 'CLOSED_WITH_CONCERN' ? '协商已结束，存在未解决顾虑，不代表全员同意。' : '协商已结束，尚未获得全员确认。');
const orbitEntries = computed<OrbitEntry[]>(() => [...entries.value].reverse().map((item) => {
  const answer = item.answer;
  const title = !answer ? "本轮尚未提交。" : answer.mode === "skip" ? "这一轮，暂时跳过。" : answer.top_id ? `最想要：${candidateName(answer.top_id)}` : "这些选项，我都不接受。";
  return {
    id: item.question_batch_id,
    label: `第 ${item.round_no} 轮`,
    title,
    description: `实际展示：${names(item.displayed_ids).join("、") || "无"}。${answer?.mode === "skip" ? "跳过未产生否定偏好。" : answer ? `提交于 ${shortDate(answer.accepted_at)}。` : "这一轮没有形成你的作答记录。"}`,
    choices: answer ? names(answer.acceptable_ids) : [],
    note: item.result_version ? `当轮方案 v${item.result_version}：${names(item.result_candidate_ids).join("、") || "无组合"}` : "当轮尚未形成方案；这里只展示实际记录。",
  };
}));

function candidateName(candidateId: string): string {
  return (
    pub.value?.candidates.find((item) => item.candidate_id === candidateId)?.name ??
    candidateId
  );
}

function names(ids: string[]): string[] {
  return ids.map(candidateName);
}

async function refresh() {
  await refreshState();

}

onMounted(refresh);
</script>

<template>
  <XpPageState v-if="loading" state="loading" description="正在读取你的选择链…" />

  <XpPageState
    v-else-if="!token"
    state="unauth"
    description="选择链只属于你本人，请用邀请链接加入后查看。"
    action-label="返回首页"
    action-to="/"
  />

  <XpPageState
    v-else-if="error && !history.length"
    state="error"
    :description="error"
    @retry="refresh"
  />

  <div v-else class="xp-page xp-history" :class="{ 'xp-history--orbit': visualHistory && entries.length }">
    <div v-if="entries.length" class="xp-view-switch" aria-label="选择回溯展示方式">
      <span>我的选择链 · 仅本人可见</span>
      <div>
        <button type="button" :class="{ selected: visualHistory }" :aria-pressed="visualHistory" @click="visualHistory = true">
          星轨回溯
        </button>
        <button type="button" :class="{ selected: !visualHistory }" :aria-pressed="!visualHistory" @click="visualHistory = false">
          列表记录
        </button>
      </div>
    </div>

    <div v-if="!visualHistory || !entries.length" class="xp-head" :class="{ 'xp-mt-24': entries.length }">
      <XpPrivateBadge text="仅本人可见" icon="clock" />
      <h1 class="xp-title xp-mt-16">你的选择链，<em>只有你知道</em>。</h1>
      <p class="xp-lede xp-mt-16">这里记录实际展示、你的接受集合与顶项，不做任何心理解读。</p>
    </div>

    <XpPageState
      v-if="!entries.length"
      state="empty"
      title="还没有作答记录"
      description="完成一次私下作答后，你的选择会按轮次记录在这里。"
    >
      <router-link :to="`/n/${id}/me/answer`" class="xp-btn xp-btn--solid">去本轮作答</router-link>
    </XpPageState>

    <ChoiceOrbit
      v-else-if="visualHistory"
      :entries="orbitEntries"
      :plan-names="finalPlanNames"
      :plan-details="finalPlanDetails"
      :plan-title="pub?.title"
      :plan-status="finalPlanStatus"
      @complete="$router.push(`/n/${id}/result`)"
    />

    <div v-else class="xp-history-list">
      <article v-for="entry in entries" :key="entry.round_no" class="xp-history-item">
        <div class="xp-between xp-wrap">
          <h3>第 {{ entry.round_no }} 轮</h3>
          <span v-if="entry.result_version" class="xp-tag xp-tag--mint">方案 v{{ entry.result_version }}</span>
          <span v-else class="xp-tag">尚未形成方案</span>
        </div>

        <p class="xp-hint xp-mt-8">实际展示 · {{ names(entry.displayed_ids).join("、") || "无" }}</p>

        <template v-if="entry.answer">
          <p class="xp-hint xp-mt-8">
            {{
              entry.answer.mode === "skip"
                ? "本轮暂时跳过，未产生否定偏好。"
                : entry.answer.acceptable_ids.length
                  ? "明确评价："
                  : "明确表示这些都不接受。"
            }}
          </p>
          <div v-if="entry.answer.acceptable_ids.length" class="xp-choice-pills">
            <span
              v-for="cid in entry.answer.acceptable_ids"
              :key="cid"
              :class="{ top: cid === entry.answer.top_id }"
            >
              {{ cid === entry.answer.top_id ? "★ " : "" }}{{ candidateName(cid) }}
            </span>
          </div>
          <p v-if="entry.answer.top_id" class="xp-hint xp-mt-8">
            本轮最想要：{{ candidateName(entry.answer.top_id) }}
          </p>
          <p class="xp-hint xp-mt-8">提交于 {{ shortDate(entry.answer.accepted_at) }}</p>
        </template>
        <template v-else>
          <p class="xp-hint xp-mt-8">本轮未提交作答，结束前仍在等待。</p>
        </template>

        <div v-if="entry.result_version" class="xp-review-row" style="margin-top: 12px">
          <span>当轮组合</span>
          <strong>
            {{ names(entry.result_candidate_ids).join("、") || "无" }}
            <template v-if="entry.result_total_cost_cents !== null">
              · ¥{{ yuan(entry.result_total_cost_cents) }}
            </template>
          </strong>
        </div>
      </article>
    </div>

    <p class="xp-hint xp-mt-16">
      发起者可以读取你明确提交的本次顾虑原文，但不会获得这份完整选择链。
    </p>
  </div>
</template>