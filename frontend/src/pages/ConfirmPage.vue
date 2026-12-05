<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { showConfirmDialog, showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import AttributeChips from "../components/AttributeChips.vue";
import CandidateCard from "../components/CandidateCard.vue";
import XpCardDeck from "../components/deck/XpCardDeck.vue";
import XpPageState from "../components/XpPageState.vue";
import XpPrivateBadge from "../components/XpPrivateBadge.vue";
import { useMotionPreference } from "../composables/useMotionPreference";
import { api, errorMessage } from "../api";
import { statusLabel, yuan } from "../format";
import { useNegotiationState } from "../useNegotiationState";
import type { Candidate } from "../types";
import type { XpCardDeckItem } from "../components/deck/types";


const route = useRoute();
const router = useRouter();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, isInitiator, polling, refresh: refreshState } = useNegotiationState(id, {});

const busy = ref(false);

const recommendation = computed(() => pub.value?.recommendation ?? null);
const resultCandidates = computed(() => {
  const ids = recommendation.value?.candidate_ids ?? [];
  return ids
    .map((cid) => pub.value?.candidates.find((item) => item.candidate_id === cid))
    .filter((item): item is NonNullable<typeof item> => item !== undefined);
});
const remaining = computed(() => {
  if (!recommendation.value || !pub.value) return null;
  return pub.value.conditions.budget_cents - recommendation.value.total_cost_cents;
});
const inConfirmWindow = computed(
  () => !!pub.value && ["PRIVATE_CONFIRM", "BEST_EFFORT"].includes(pub.value.status),
);
const decision = computed(() => me.value?.confirmation?.decision ?? null);
const staleConfirmation = computed(
  () =>
    !!me.value?.confirmation &&
    !!recommendation.value &&
    me.value.confirmation.result_version !== recommendation.value.result_version,
);
const currentDecision = computed(() => {
  const confirmation = me.value?.confirmation;
  if (!confirmation || !recommendation.value) return null;
  return confirmation.result_version === recommendation.value.result_version
    ? confirmation.decision
    : null;
});

interface ConfirmDeckItem extends XpCardDeckItem {
  candidate: Candidate;
}

const deckItems = computed<ConfirmDeckItem[]>(() =>
  resultCandidates.value.map((candidate) => ({
    cardKey: candidate.candidate_id,
    title: candidate.name,
    candidate,
  })),
);

const { capability } = useMotionPreference();
const reduced = computed(() => capability.value.reduced);

async function refresh() {
  await refreshState();

}

async function accept() {
  if (!token.value || !me.value || !recommendation.value || busy.value) return;
  if (recommendation.value.requires_attribute_confirmation) {
    error.value = "当前方案仍依赖未确认属性来满足硬底线，请先由发起者完成属性核实。";
    return;
  }
  try {
    await showConfirmDialog({
      title: "接受这份组合",
      message: "你的确认只针对当前版本。之后如果公共条件或组合发生变化，需要重新确认。",
      confirmButtonText: "我接受这个组合",
    });
  } catch {
    return;
  }
  busy.value = true;
  try {
    await api.confirmResult(id, recommendation.value.result_version, token.value, {
      decision_config_version: me.value.decision_config_version,
      accept: true,
      reason: null,
    });
    showToast("已确认接受当前版本");
    await refresh();
  } catch (err) {
    // 先刷新（refresh 内会清空 error），再落错误信息，确保失败原因可见
    await refresh();
    error.value = errorMessage(err);
  } finally {
    busy.value = false;
  }
}

async function raiseConcern() {
  if (!token.value || !me.value || !recommendation.value || busy.value) return;
  if (decision.value === "reject") {
    router.push(`/n/${id}/me/concern`);
    return;
  }
  try {
    await showConfirmDialog({
      title: "先表达顾虑",
      message:
        "这将暂停本版本的接受确认，进入补充顾虑阶段。顾虑原文只交给发起者，默认不附身份。",
      confirmButtonText: "继续表达顾虑",
    });
  } catch {
    return;
  }
  busy.value = true;
  try {
    await api.confirmResult(id, recommendation.value.result_version, token.value, {
      decision_config_version: me.value.decision_config_version,
      accept: false,
      reason: null,
    });
    router.push(`/n/${id}/me/concern`);
  } catch (err) {
    await refresh();
    error.value = errorMessage(err);
  } finally {
    busy.value = false;
  }
}

// 等待其他成员确认时自动更新（全员接受即完成）

onMounted(() => {
  void refresh();
  polling.start();
});
</script>

<template>
  <XpPageState v-if="loading" state="loading" description="正在读取待确认方案…" />

  <XpPageState
    v-else-if="!token"
    state="unauth"
    description="请使用邀请链接加入后，再作出私下确认。"
    action-label="返回首页"
    action-to="/"
  />

  <XpPageState
    v-else-if="error && !pub"
    state="error"
    :description="error"
    @retry="refresh"
  />

  <div v-else-if="pub && me" class="xp-page xp-confirm">
    <div class="xp-head">
      <XpPrivateBadge text="明确表态 · 不默认同意" icon="shield" />
      <h1 class="xp-title xp-mt-16">方案稳定了，<em>想听听你的确认</em>。</h1>
      <p class="xp-lede xp-mt-16">稳定不代表同意。只有当前参与成员针对同一版本明确接受，才标记为当前参与成员已确认。</p>
    </div>

    <XpPageState
      v-if="!recommendation"
      state="empty"
      title="还没有可确认的方案"
      :description="`当前状态为「${statusLabel(pub.status)}」。方案形成后会在这里请求你的确认。`"
    >
      <router-link :to="`/n/${id}`" class="xp-btn">回到公共看板</router-link>
    </XpPageState>

    <template v-else>
      <section class="xp-panel">
        <div class="xp-panel-head">
          <div>
            <span class="xp-kicker">PROPOSAL V{{ recommendation.result_version }}</span>
            <h2 class="xp-mt-8">{{ pub.title }}</h2>
            <p>方案版本 v{{ recommendation.result_version }} · 第 {{ pub.round_no }} 轮后</p>
          </div>
          <span class="xp-tag xp-tag--peach">{{ statusLabel(pub.status) }}</span>
        </div>

        <div class="xp-metrics">
          <div class="xp-metric">
            <div class="xp-metric-label"><AppIcon name="wallet" :size="15" /> 总费用</div>
            <div class="xp-metric-value">
              ¥{{ yuan(recommendation.total_cost_cents) }}
              <small>/ ¥{{ yuan(pub.conditions.budget_cents) }}</small>
            </div>
            <p class="xp-metric-desc">
              <template v-if="remaining !== null">
                预算内，还余 <span class="xp-mint-text">¥{{ yuan(remaining) }}</span>
              </template>
            </p>
          </div>
          <div class="xp-metric">
            <div class="xp-metric-label"><AppIcon name="plate" :size="15" /> 组合数量</div>
            <div class="xp-metric-value">
              {{ recommendation.candidate_ids.length }}
              <small>/ {{ pub.conditions.exact_count }}</small>
            </div>
            <p class="xp-metric-desc">{{ recommendation.source === "optimal" ? "当前估计偏好模型下最优" : "当前估计偏好模型下可行" }}</p>
          </div>
          <div class="xp-metric">
            <div class="xp-metric-label"><AppIcon name="users" :size="15" /> 确认方式</div>
            <div class="xp-metric-value" style="font-size: 16px">逐人明确接受</div>
            <p class="xp-metric-desc">离开页面或超时不视为同意</p>
          </div>
        </div>

        <XpCardDeck
          class="xp-mt-24"
          :items="deckItems"
          :reduced="reduced"
          :max-cards="6"
          label="本版方案候选卡组"
        >
          <template #card="{ item, isFront }">
            <CandidateCard v-if="isFront" :candidate="item.candidate" badge="本版方案" />
            <div v-else class="xp-confirm-card-back">
              <span class="xp-confirm-card-kicker">PUBLIC PLAN · V{{ recommendation.result_version }}</span>
              <h3>{{ item.candidate.name }}</h3>
              <p class="xp-confirm-card-meta">
                {{ item.candidate.category }} · {{ yuan(item.candidate.cost_cents) }}
              </p>
              <AttributeChips :attributes="item.candidate.attributes" show-source dark />
              <p class="xp-confirm-card-note">
                仅展示公共方案字段，不含成员个人回答、理由或底线来源。
              </p>
            </div>
          </template>
        </XpCardDeck>

        <div class="xp-review xp-mt-16">
          <div class="xp-review-row">
            <span>总预算</span><strong>不超过 ¥{{ yuan(pub.conditions.budget_cents) }}</strong>
          </div>
          <div class="xp-review-row">
            <span>目标数量</span><strong>{{ pub.conditions.exact_count }} 项</strong>
          </div>
          <div class="xp-review-row">
            <span>公共条件版本</span><strong>v{{ pub.conditions.condition_version }}</strong>
          </div>
        </div>

        <div v-if="recommendation.requires_attribute_confirmation" class="xp-note xp-note--warn xp-mt-16">
          <AppIcon name="info" :size="15" />
          <span>当前方案依赖候选 {{ recommendation.unconfirmed_candidate_ids.join("、") }} 的未知属性来满足硬底线。核实前只能表达顾虑，不能接受定案。</span>
        </div>

        <div v-if="staleConfirmation" class="xp-note xp-note--warn xp-mt-16">
          <AppIcon name="info" :size="15" />
          <span>
            你对方案 v{{ me.confirmation?.result_version }} 的表态已因版本更新失效，
            请针对当前 v{{ recommendation.result_version }} 重新确认。
          </span>
        </div>

        <div
          v-if="me.confirmation && !staleConfirmation"
          class="xp-note xp-mt-16"
          :class="{ 'xp-note--warn': me.confirmation.decision === 'reject' }"
        >
          <AppIcon name="info" :size="15" />
          <span v-if="me.confirmation.decision === 'accept'">
            你已接受方案 v{{ me.confirmation.result_version }}，等待其他成员明确表态。
          </span>
          <span v-else>
            你已针对方案 v{{ me.confirmation.result_version }} 提出顾虑，等待发起者处理。
          </span>
        </div>

        <div v-if="pub.status === 'CONCERN_COLLECTING' && me.confirmation?.decision === 'accept'" class="xp-note xp-note--warn xp-mt-16">
          <AppIcon name="chat" :size="15" />
          <span>已有成员提出顾虑，发起者正在处理。你的接受记录会保留；若方案调整，需要重新确认。</span>
        </div>

        <div v-if="pub.status === 'CONCERN_COLLECTING' && !me.confirmation" class="xp-note xp-note--warn xp-mt-16">
          <AppIcon name="chat" :size="15" />
          <span>本版本已暂停确认，发起者正在处理其他成员的补充顾虑。处理完成后会重新请求确认。</span>
        </div>

        <div v-if="error" class="xp-error xp-mt-16" role="alert">{{ error }}</div>

        <div class="xp-confirm-actions">
          <button
            type="button"
            class="xp-btn xp-btn--solid"
            :disabled="!inConfirmWindow || currentDecision === 'accept' || recommendation.requires_attribute_confirmation || busy"
            @click="accept"
          >
            <AppIcon name="check" :size="16" />
            {{ currentDecision === "accept" ? "已接受当前版本" : "我接受这个组合" }}
          </button>
          <button
            type="button"
            class="xp-btn"
            :disabled="(!inConfirmWindow && currentDecision !== 'reject') || currentDecision === 'accept' || busy"
            @click="raiseConcern"
          >
            <AppIcon name="chat" :size="16" />
            {{ currentDecision === "reject" ? "补充我的顾虑" : "我还有顾虑" }}
          </button>
        </div>
        <p class="xp-hint xp-mt-16" style="text-align: center">
          两个动作都必须由你主动选择。页面不会预选接受，也不会把停留时长当作同意。
        </p>
      </section>

      <section v-if="pub.status === 'FINALIZED'" class="xp-panel xp-mt-16">
        <div class="xp-between xp-wrap">
          <div>
            <span class="xp-kicker">RESOLVED</span>
            <h2 class="xp-mt-8">当前参与成员已确认</h2>
            <p class="xp-hint xp-mt-8">当前参与成员都接受了方案 v{{ recommendation.result_version }}。</p>
          </div>
          <router-link :to="`/n/${id}/result`" class="xp-btn xp-btn--solid">查看最终方案</router-link>
        </div>
      </section>
    </template>
  </div>
</template>
<style scoped>
.xp-confirm-card-back {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 330px;
}

.xp-confirm-card-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.xp-confirm-card-back h3 {
  margin: 0;
  color: var(--xp-ink-strong);
  font-size: 22px;
  font-weight: 400;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.xp-confirm-card-meta {
  margin: 0;
  color: var(--xp-muted);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.xp-confirm-card-back .xp-attr-row {
  margin-top: 4px;
}

.xp-confirm-card-note {
  margin: auto 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--xp-line);
  color: var(--xp-faint);
  font-size: 12px;
  line-height: 1.8;
}

@media (max-width: 640px) {
  .xp-confirm-card-back {
    min-height: 300px;
  }
}
</style>