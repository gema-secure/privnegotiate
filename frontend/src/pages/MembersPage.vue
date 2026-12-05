<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api, ApiError, errorMessage } from "../api";
import { session } from "../session";
import { useNegotiationState } from "../useNegotiationState";
import { useConfirm } from "../composables/useConfirm";
import { useMotionPreference } from "../composables/useMotionPreference";
import XpCardDeck from "../components/deck/XpCardDeck.vue";
import XpPageState from "../components/XpPageState.vue";
import type { MembershipState, RetainedConstraints } from "../types";
import type { XpCardDeckItem } from "../components/deck/types";

const id = Number(useRoute().params.id);
const { pub, loading, error, token, refresh: refreshState, polling } = useNegotiationState(id, { personal: false });
const confirm = useConfirm();

const memberToken = computed(() => token.value ?? "");
const state = ref<MembershipState | null>(null);
const retained = ref<RetainedConstraints | null>(null);
const busy = ref(false);
const reason = ref("");
const closed = computed(
  () => !!pub.value && ["FINALIZED", "CLOSED_WITH_CONCERN", "CLOSED_UNCONFIRMED"].includes(pub.value.status),
);
const initiator = computed(() => session.current?.role === "initiator");
const name = (mid: number) => state.value?.members.find((m) => m.member_id === mid)?.display_name ?? "已退出成员";
const statusLabels: Record<string, string> = {
  pending: "等待逐人授权",
  effective: "已生效",
  rejected: "已拒绝",
  cancelled: "已撤销",
  expired: "授权已失效",
};

interface MemberDeckItem extends XpCardDeckItem {
  member: MembershipState["members"][number];
}

const memberItems = computed<MemberDeckItem[]>(() =>
  (state.value?.members ?? []).map((member) => ({
    cardKey: String(member.member_id),
    title: member.display_name,
    member,
  })),
);

const { capability } = useMotionPreference();
const reduced = computed(() => capability.value.reduced);

async function refresh() {
  await refreshState();
  if (!memberToken.value) return;
  try {
    try {
      state.value = await api.membership(id, memberToken.value);
      retained.value = null;
    } catch (err) {
      if (!(err instanceof ApiError) || err.status !== 401) throw err;
      retained.value = await api.retainedConstraints(id, memberToken.value);
      state.value = null;
    }
  } catch (err) {
    error.value = errorMessage(err);
  }
}

async function run(action: () => Promise<unknown>, message?: string) {
  if (busy.value) return;
  if (message && !(await confirm({ title: "请明确确认", message }))) return;
  busy.value = true;
  error.value = "";
  try {
    await action();
    await refresh();
  } catch (err) {
    error.value = errorMessage(err);
  } finally {
    busy.value = false;
  }
}

function leave() {
  if (!state.value) return;
  const ver = state.value.membership_version;
  run(
    () => api.leave(id, memberToken.value, ver),
    "我明确退出当前共同结果。个人效用和本人替代要求退出，已确认整组禁忌保留。旧确认失效；少于三人或发起者离开将按未确认结束。",
  );
}

function remove(target: number) {
  if (!state.value) return;
  if (!reason.value.trim()) {
    error.value = "请填写移除原因。";
    return;
  }
  const ver = state.value.membership_version;
  run(
    () => api.requestRemoval(id, target, memberToken.value, ver, reason.value),
    "提出请求不会立即移除。必须由所有其余参与者（至少两人，含发起者）分别明确授权，目标本人不参与授权。移除仅取消其后续作答与个人效用，已确认的整组禁忌仍将生效。",
  );
}

function authorize(rid: number, approve: boolean) {
  if (!state.value) return;
  const ver = state.value.membership_version;
  run(
    () => api.authorizeRemoval(id, rid, memberToken.value, ver, approve),
    approve
      ? "我同意本次移除：仅取消其后续作答与个人效用，已确认整组禁忌仍将生效。成员集合变化会使本次未完成授权失效。"
      : "我不同意本次移除。该请求将结束，目标成员继续参与。",
  );
}

function withdraw(cid: string) {
  if (!retained.value) return;
  const ver = retained.value.preference_version;
  run(
    () => api.withdrawRetained(id, cid, memberToken.value, ver),
    "我明确撤回本条由本人提出的整组禁忌。其他成员对同项的禁忌继续有效；未结束的协商将重新计算并重新确认。",
  );
}

onMounted(() => {
  void refresh();
  polling.start();
});
</script>

<template>
  <XpPageState v-if="loading" state="loading" description="正在读取成员信息…" />

  <XpPageState
    v-else-if="!memberToken && !retained"
    state="unauth"
    description="请使用自己的成员身份进入。"
    action-label="返回首页"
    action-to="/"
  />

  <div v-else class="xp-page xp-members">
    <div class="xp-head">
      <span class="xp-kicker">MEMBERSHIP, WITH CARE</span>
      <h1 class="xp-title xp-mt-16">一起决定，<em>也可以好好退出</em>。</h1>
      <p class="xp-lede xp-mt-16">成员变化不会抹掉已确认的整组禁忌；个人选择与完整选择链仍只属于本人。</p>
    </div>

    <section class="xp-panel">
      <div class="xp-panel-head">
        <div>
          <span class="xp-kicker">THE TABLE</span>
          <h2 class="xp-mt-8">成员与退出</h2>
          <p>首次开轮后不能新增或替换成员。失联仍保留其底线、效用和确认权，不视为同意。</p>
        </div>
        <span class="xp-tag" :class="closed ? '' : 'xp-tag--mint'">{{ closed ? "协商已结束" : "协商进行中" }}</span>
      </div>

      <p v-if="error" class="xp-error" role="alert">{{ error }}</p>
      <div class="xp-actions">
        <button type="button" class="xp-btn xp-btn--small" :disabled="busy" @click="refresh">刷新</button>
      </div>

      <template v-if="state">
        <div class="xp-mt-24 xp-between xp-wrap">
          <span class="xp-label">当前参与 {{ state.members.length }} 人</span>
          <span class="xp-label">{{ closed ? "协商已结束" : "协商进行中" }}</span>
        </div>

        <div v-if="!closed && state.response_status === 'UNRESPONSIVE'" class="xp-note xp-note--warn xp-mt-16">
          <span>你被标记为未响应，参与资格和底线继续保留。</span>
          <button class="xp-btn xp-btn--small" :disabled="busy" @click="run(() => api.returnToActive(id, memberToken))">
            我已返回
          </button>
        </div>

        <div v-if="initiator && !closed" class="xp-field xp-mt-16">
          <label for="removal-reason">移除原因（仅受控审计保存）</label>
          <input id="removal-reason" v-model="reason" class="xp-input" maxlength="500" />
        </div>

        <XpCardDeck
          class="xp-mt-24"
          :items="memberItems"
          :reduced="reduced"
          :max-cards="6"
          label="成员与角色卡组"
        >
          <template #card="{ item, isFront }">
            <article v-if="isFront" class="xp-member-row xp-member-card">
              <div class="xp-member-name">
                <span class="xp-avatar" aria-hidden="true">{{ item.member.display_name.slice(0, 1) }}</span>
                <span>
                  {{ item.member.display_name }}
                  <span v-if="item.member.role === 'initiator'" class="xp-tag" style="margin-left: 8px">发起者</span>
                </span>
              </div>
              <div class="xp-member-card-meta">
                <span class="xp-tag" :class="closed ? '' : 'xp-tag--mint'">
                  {{ closed ? "协商已结束" : "协商进行中" }}
                </span>
                <span class="xp-label">#{{ item.member.member_id }}</span>
              </div>
              <div
                v-if="initiator && !closed && item.member.member_id !== session.current?.memberId"
                class="xp-member-actions"
              >
                <button
                  type="button"
                  class="xp-btn xp-btn--small xp-btn--ghost"
                  :disabled="busy"
                  @click="run(() => api.markUnresponsive(id, item.member.member_id, memberToken, state!.membership_version))"
                >
                  申请标记未响应
                </button>
                <button
                  v-if="item.member.role !== 'initiator'"
                  type="button"
                  class="xp-btn xp-btn--small xp-btn--danger"
                  :disabled="busy"
                  @click="remove(item.member.member_id)"
                >
                  提出移除
                </button>
              </div>
              <p v-else class="xp-member-card-note">
                此成员卡只呈现身份与角色；个人回答、理由与底线来源不会展示。
              </p>
            </article>
            <div v-else class="xp-member-card-back">
              <span class="xp-member-card-kicker">MEMBER · #{{ item.member.member_id }}</span>
              <h3>{{ item.member.display_name }}</h3>
              <dl class="xp-member-facts">
                <div>
                  <dt>角色</dt>
                  <dd>{{ item.member.role === "initiator" ? "发起者" : "参与者" }}</dd>
                </div>
                <div>
                  <dt>协商状态</dt>
                  <dd>{{ closed ? "已结束" : "进行中" }}</dd>
                </div>
                <div>
                  <dt>可见范围</dt>
                  <dd>仅成员身份与角色</dd>
                </div>
              </dl>
              <p class="xp-member-card-note">
                翻面只用于查看成员信息，不会改变成员状态。移除与退出仍由正面按钮和二次确认完成。
              </p>
            </div>
          </template>
        </XpCardDeck>
        <p class="xp-hint xp-mt-16">未响应标记须当前题包已过截止时间且未作答；不展示个人响应标签。</p>

        <div class="xp-subhead">
          <h2>移除请求</h2>
          <span class="xp-tag">{{ state.removals.length }} 条</span>
        </div>
        <div class="xp-removal-list">
          <article v-for="request in state.removals" :key="request.request_id" class="xp-removal">
            <p>
              请求 #{{ request.request_id }} · {{ name(request.target_member_id) }} ·
              {{ statusLabels[request.status] ?? request.status }}
            </p>
            <p class="xp-hint xp-mt-8">{{ request.notice }}</p>
            <p v-if="request.my_vote !== null" class="xp-hint xp-mt-8">
              本人已{{ request.my_vote ? "授权" : "拒绝" }}本次移除
            </p>
            <div v-if="request.can_vote && request.my_vote === null && !closed" class="xp-actions xp-mt-16">
              <button type="button" class="xp-btn xp-btn--small xp-btn--danger" :disabled="busy" @click="authorize(request.request_id, true)">
                明确授权
              </button>
              <button type="button" class="xp-btn xp-btn--small" :disabled="busy" @click="authorize(request.request_id, false)">
                拒绝移除
              </button>
            </div>
            <button
              v-if="initiator && request.status === 'pending' && !closed"
              type="button"
              class="xp-btn xp-btn--small xp-btn--ghost xp-mt-16"
              :disabled="busy"
              @click="run(() => api.cancelRemoval(id, request.request_id, memberToken, state!.membership_version))"
            >
              撤销请求
            </button>
          </article>
        </div>

        <button v-if="!closed" type="button" class="xp-btn xp-btn--danger xp-mt-24" :disabled="busy" @click="leave">
          本人主动离开
        </button>
      </template>

      <template v-else-if="retained">
        <div class="xp-subhead">
          <h2>你已{{ retained.membership_status === "LEFT" ? "离开" : "被移除" }}</h2>
        </div>
        <p class="xp-hint xp-mt-16">原参与权限已失效。本人凭证仅可查看或逐条撤回保留的整组禁忌；协商结束后不可改写历史结果。</p>
        <div class="xp-retained">
          <article v-for="constraint in retained.constraints" :key="constraint.constraint_id" class="xp-concern">
            <p>本人整组禁忌：{{ constraint.candidate_ids.join("、") }}</p>
            <button type="button" class="xp-btn xp-btn--small xp-mt-16" :disabled="busy" @click="withdraw(constraint.constraint_id)">
              明确撤回本条
            </button>
          </article>
        </div>
        <p v-if="!retained.constraints.length" class="xp-hint xp-mt-16">没有本人仍生效的整组禁忌。</p>
      </template>
    </section>
  </div>
</template>
<style scoped>
.xp-member-card {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 12px;
  min-height: 232px;
  padding: 18px;
  border: 1px solid var(--xp-line);
  border-radius: 12px;
  background: rgba(33, 28, 23, 0.035);
}

.xp-member-card .xp-member-name {
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}

.xp-member-card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.xp-member-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: auto;
}

.xp-member-card-note {
  margin: auto 0 0;
  color: var(--xp-faint);
  font-size: 12px;
  line-height: 1.8;
}

.xp-member-card-back {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 232px;
}

.xp-member-card-kicker {
  color: var(--xp-lilac);
  font-family: var(--xp-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.xp-member-card-back h3 {
  margin: 0;
  color: var(--xp-ink-strong);
  font-size: 22px;
  font-weight: 400;
}

.xp-member-facts {
  display: grid;
  gap: 8px;
  margin: 4px 0 0;
  padding: 0;
}

.xp-member-facts div {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--xp-line);
}

.xp-member-facts dt {
  color: var(--xp-muted);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.xp-member-facts dd {
  margin: 0;
  color: var(--xp-ink);
  font-size: 12px;
  text-align: right;
}

@media (max-width: 640px) {
  .xp-member-card,
  .xp-member-card-back {
    min-height: 210px;
  }
}
</style>
