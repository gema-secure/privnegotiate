<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppIcon from "../components/AppIcon.vue";
import PublicHeader from "../components/PublicHeader.vue";
import { api, errorMessage } from "../api";
import { getSession, saveSession } from "../session";

const route = useRoute();
const router = useRouter();
const negotiationId = Number(route.params.negotiationId);
const inviteToken = String(route.params.inviteToken ?? "");

const name = ref("");
const error = ref("");
const submitting = ref(false);

const existing = getSession(negotiationId);

async function join() {
  if (existing || submitting.value) return;
  error.value = "";
  const displayName = name.value.trim();
  if (!displayName || displayName.length > 32) {
    error.value = "请填写 1–32 字的称呼。";
    return;
  }
  submitting.value = true;
  try {
    const result = await api.join(negotiationId, {
      invite_token: inviteToken,
      display_name: displayName,
    });
    saveSession(negotiationId, {
      memberId: result.member_id,
      token: result.member_token,
      displayName: result.display_name,
      role: result.role,
    });
    router.replace(`/n/${negotiationId}`);
  } catch (err) {
    error.value = errorMessage(err);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="xp-public">
    <PublicHeader />
    <main class="xp-page xp-page--narrow">
      <section class="xp-head">
        <span class="xp-kicker">A SEAT AT THE TABLE</span>
        <h1 class="xp-title xp-mt-16">你的一票，<br />先为自己而选。</h1>
        <p class="xp-lede xp-mt-16">
          这是一个成员邀请入口。加入后才能查看共同条件与公共进度；本页不提供匿名预览。
        </p>
      </section>

      <div v-if="existing" class="xp-note xp-note--warn">
        <AppIcon name="info" :size="14" />
        <span>
          本设备已有「{{ existing.displayName }}」的参与身份。
          <router-link :to="`/n/${negotiationId}`" class="xp-strong">进入我的协商 ↗</router-link>
        </span>
      </div>

      <section v-if="!existing" class="xp-panel xp-mt-24">
        <div class="xp-panel-head">
          <div>
            <span class="xp-kicker">YOUR IDENTITY</span>
            <h2 class="xp-mt-12">建立我的参与身份</h2>
            <p>加入后你将以成员身份参与作答，并能查看公共进度。</p>
          </div>
          <span class="xp-tag">独立入口</span>
        </div>

        <div class="xp-field">
          <label for="join-name">你的称呼</label>
          <input
            id="join-name"
            v-model="name"
            class="xp-input"
            maxlength="32"
            placeholder="大家熟悉的称呼即可"
            autocomplete="nickname"
            @keyup.enter="join"
          />
          <span class="xp-hint">称呼用于参与协商，不会公开你的完整回答。</span>
        </div>

        <div v-if="error" class="xp-error xp-mt-16" role="alert">{{ error }}</div>

        <div class="xp-form-actions">
          <p><AppIcon name="lock" :size="13" /> 请保管好自己的独立参与入口。</p>
          <div class="xp-actions">
            <button type="button" class="xp-btn xp-btn--solid" :disabled="submitting" @click="join">
              {{ submitting ? "正在加入…" : "加入并确认我的底线" }}
              <AppIcon name="arrow" :size="15" />
            </button>
          </div>
        </div>
      </section>

      <div class="xp-note xp-mt-16">
        <AppIcon name="shield" :size="14" />
        <span>
          加入后先确认两类底线：整组必须避开的候选项，以及只需你本人不参与的候选项。
          发起者无权代替你修改或放宽。
        </span>
      </div>
    </main>
  </div>
</template>