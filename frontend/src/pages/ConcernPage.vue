<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import XpPageState from "../components/XpPageState.vue";
import XpPrivateBadge from "../components/XpPrivateBadge.vue";
import { api, errorMessage } from "../api";
import { shortDate } from "../format";
import { useNegotiationState } from "../useNegotiationState";
import type { MyConcern } from "../types";


const route = useRoute();
const router = useRouter();
const id = Number(route.params.id);
const { pub, me, history, loading, error, token, isInitiator, polling, refresh: refreshState } = useNegotiationState(id, {});

const submitting = ref(false);
const acknowledged = ref(false);
const text = ref("");
const submitted = ref(false);

const recommendation = computed(() => pub.value?.recommendation ?? null);
const canSubmit = computed(
  () =>
    !!pub.value &&
    !!recommendation.value &&
    pub.value.status === "CONCERN_COLLECTING" &&
    me.value?.confirmation?.decision === "reject" &&
    !submitted.value,
);
const myConcerns = computed(() => me.value?.concerns ?? []);

const SUMMARY_SOURCE_LABEL: Record<MyConcern["summary_source"], string> = {
  llm: "AI 摘要",
  manual: "人工修正摘要",
  none: "无摘要",
};

const CONCERN_REASON: Record<string, string> = {
  llm_disabled: "AI 文本能力未启用",
  llm_unavailable: "AI 服务暂时不可用",
  llm_bad_output: "AI 输出不合规",
  empty_input: "输入为空",
};

function concernDegradedText(concern: MyConcern): string {
  const reason = concern.summary_degraded_reason;
  const text = reason ? CONCERN_REASON[reason] ?? reason : "";
  return text ? `（${text}）` : "";
}

async function refresh() {
  await refreshState();
  submitted.value = !!me.value?.concerns.some(item => item.result_version === pub.value?.recommendation?.result_version);
}

async function submit() {
  if (!me.value || !recommendation.value || !token.value || submitting.value) return;
  error.value = "";
  if (!acknowledged.value) {
    error.value = "请先确认了解本次顾虑的分享范围。";
    return;
  }
  if (!text.value.trim()) {
    error.value = "请填写你想说明的顾虑。";
    return;
  }
  submitting.value = true;
  try {
    await api.submitConcern(id, token.value, {
      result_version: recommendation.value.result_version,
      text: text.value.trim(),
      share_acknowledged: true,
    });
    submitted.value = true;
    showToast("顾虑已提交，等待发起者处理");
    await refresh();
  } catch (err) {
    error.value = errorMessage(err);
  } finally {
    submitting.value = false;
  }
}

onMounted(refresh);
</script>

<template>
  <XpPageState v-if="loading" state="loading" description="正在读取确认状态…" />

  <XpPageState
    v-else-if="!token"
    state="unauth"
    description="请使用邀请链接加入后，再补充顾虑。"
    action-label="返回首页"
    action-to="/"
  />

  <XpPageState
    v-else-if="error && !pub"
    state="error"
    :description="error"
    @retry="refresh"
  />

  <div v-else-if="pub && me" class="xp-page xp-concern-page">
    <div class="xp-head">
      <XpPrivateBadge text="只共享这一次的内容" icon="chat" />
      <h1 class="xp-title xp-mt-16">把没被方案照顾到的，<em>写下来</em>。</h1>
      <p class="xp-lede xp-mt-16">顾虑不会自动变成硬约束，也不会替你接受当前组合。</p>
    </div>

    <XpPageState
      v-if="!recommendation"
      state="empty"
      title="当前没有待说明的方案"
      description="方案形成后才能补充针对该版本的顾虑。"
    >
      <router-link :to="`/n/${id}`" class="xp-btn">回到公共看板</router-link>
    </XpPageState>

    <XpPageState
      v-else-if="!canSubmit && !submitted"
      state="empty"
      title="还没有进入补充顾虑阶段"
      :description="`请先在私下确认页选择「我还有顾虑」。当前状态为「${pub.status}」。`"
    >
      <router-link :to="`/n/${id}/me/confirm`" class="xp-btn xp-btn--solid">去私下确认</router-link>
    </XpPageState>

    <template v-else>
      <section v-if="submitted" class="xp-panel">
        <div class="xp-panel-head">
          <div>
            <span class="xp-kicker">RECORDED</span>
            <h2 class="xp-mt-8">顾虑已提交</h2>
            <p>发起者只能看到你明确提交的这段内容，默认不附身份，也看不到你的历史回答与完整选择链。</p>
          </div>
          <span class="xp-tag xp-tag--peach">等待处理</span>
        </div>

        <div class="xp-review">
          <div v-for="concern in myConcerns" :key="concern.concern_id" class="xp-review-row">
            <span>v{{ concern.result_version }} · {{ shortDate(concern.created_at) }}</span>
            <strong>{{ concern.status === "open" ? "待处理" : concern.status }}</strong>
          </div>
        </div>

        <div class="xp-concern-list">
          <article v-for="concern in myConcerns" :key="concern.concern_id" class="xp-concern">
            <span class="xp-label">方案 v{{ concern.result_version }} · 你提交的原文</span>
            <blockquote>{{ concern.text }}</blockquote>
            <div class="xp-concern-summary">
              <div class="xp-between">
                <span class="xp-label">摘要</span>
                <span class="xp-tag" :class="concern.summary_source === 'llm' ? 'xp-tag--mint' : ''">
                  {{ SUMMARY_SOURCE_LABEL[concern.summary_source] }}
                </span>
              </div>
              <p v-if="concern.summary">{{ concern.summary }}</p>
              <p v-else class="xp-hint">本次没有生成摘要，原文仍完整交给发起者。</p>
              <p v-if="concern.summary_degraded" class="xp-hint">
                AI 摘要不可用{{ concernDegradedText(concern) }}，不影响你的提交。
              </p>
            </div>
            <p class="xp-hint xp-mt-8">原文完整保留，不被摘要替换。</p>
          </article>
        </div>

        <div class="xp-form-actions">
          <p>等待发起者决定继续协商或保留异议结束。</p>
          <div class="xp-actions">
            <router-link :to="`/n/${id}`" class="xp-btn">回到公共看板</router-link>
            <router-link :to="`/n/${id}/me/history`" class="xp-btn xp-btn--solid">查看我的选择链</router-link>
          </div>
        </div>
      </section>

      <section v-else class="xp-panel">
        <div class="xp-panel-head">
          <div>
            <span class="xp-kicker">CONCERN</span>
            <h2 class="xp-mt-8">补充你的顾虑</h2>
          </div>
          <span class="xp-tag">方案 v{{ recommendation.result_version }}</span>
        </div>

        <div class="xp-note xp-note--warn">
          <AppIcon name="info" :size="15" />
          <span>
            本次补充顾虑将交给发起者，默认不附身份；历史回答和完整选择链不会共享。
            内容本身可能让人推测身份，请自行决定如何表述。
          </span>
        </div>

        <div class="xp-note xp-mt-16">
          <AppIcon name="sparkles" :size="15" />
          <span>
            提交后可能生成一段 AI 辅助摘要，供发起者快速阅读并标注来源；AI 不可用时会降级为无摘要。
            你的原文始终完整保留，发起者也可以手工修正摘要。
          </span>
        </div>

        <div class="xp-concern-form">
          <label class="xp-check">
            <input v-model="acknowledged" type="checkbox" />
            <span>我已了解上述分享范围，并同意将这段内容交给发起者。</span>
          </label>

          <div class="xp-field">
            <label for="concern-text">顾虑原文</label>
            <textarea
              id="concern-text"
              v-model="text"
              class="xp-textarea"
              maxlength="2000"
              placeholder="例如：这个组合里没有我能吃的主食，希望下一轮能补一项。"
            />
            <span class="xp-hint">{{ text.length }} / 2000 字 · 原文完整保留</span>
          </div>
        </div>

        <div v-if="error" class="xp-error xp-mt-16" role="alert">{{ error }}</div>

        <div class="xp-form-actions">
          <p><AppIcon name="lock" :size="14" /> 不分享其他成员的回答</p>
          <div class="xp-actions">
            <button type="button" class="xp-btn" @click="router.push(`/n/${id}/me/confirm`)">
              返回确认页
            </button>
            <button type="button" class="xp-btn xp-btn--solid" :disabled="submitting" @click="submit">
              {{ submitting ? "正在提交…" : "提交本次顾虑" }}
              <AppIcon name="arrow" :size="16" />
            </button>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>