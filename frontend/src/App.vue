<script setup lang="ts">
import { computed, defineAsyncComponent, watch } from "vue";
import { useRoute } from "vue-router";
import { showToast } from "vant";
import AppIcon from "./components/AppIcon.vue";
import ScrollProgress from "./components/ScrollProgress.vue";
import StageMark from "./components/stage/StageMark.vue";
import StageProgress from "./components/stage/StageProgress.vue";
import StageReveal from "./components/stage/StageReveal.vue";
import PointerFollower from "./components/stage/PointerFollower.vue";
import TransitionOverlay from "./components/stage/TransitionOverlay.vue";
import { useScrollStage } from "./composables/useScrollStage";
import { loadSession, saveSession, session, sessionNotice } from "./session";

const StageAtmosphere = defineAsyncComponent(() => import("./components/stage/StageAtmosphere.vue"));

const route = useRoute();
useScrollStage();

const immersive = computed(() => {
  const path = route.path;
  return path === "/experience" || path.endsWith("/me/history") || path.endsWith("/result");
});

function retrySaveIdentity() {
  if (session.negotiationId !== null && session.current) saveSession(session.negotiationId, session.current);
}

const negotiationId = computed(() => {
  const value = Number(route.params.id);
  return Number.isFinite(value) && value > 0 ? value : null;
});

watch(
  negotiationId,
  (id) => {
    if (id !== null) loadSession(id);
  },
  { immediate: true },
);

interface NavItem {
  key: string;
  label: string;
  icon: string;
  to: string;
}

const navItems = computed<NavItem[]>(() => {
  const id = negotiationId.value;
  if (id === null) return [];
  const role = session.current?.role;
  const items: NavItem[] = [
    { key: "board", label: "协商对话", icon: "chat", to: `/n/${id}` },
    { key: "answer", label: "私下作答", icon: "edit", to: `/n/${id}/me/answer` },
    { key: "history", label: "我的选择链", icon: "clock", to: `/n/${id}/me/history` },
    { key: "members", label: "成员与退出", icon: "users", to: `/n/${id}/members` },
    { key: "bottomlines", label: "我的底线", icon: "shield", to: `/n/${id}/me/bottomlines` },
  ];
  if (role === "initiator") {
    items.push({ key: "manage", label: "协商设置", icon: "settings", to: `/n/${id}/manage` });
  }
  items.push({ key: "result", label: "协商结果", icon: "check", to: `/n/${id}/result` });
  return items;
});

const currentKey = computed(() => {
  const name = String(route.name ?? "");
  return name === "boardClassic" ? "board" : name;
});

const member = computed(() => session.current);
const inviteLink = computed(() => {
  const id = negotiationId.value;
  const invite = session.current?.inviteToken;
  if (id === null || !invite) return "";
  return `${window.location.origin}/join/${id}/${invite}`;
});

const secondaryNav = computed(() => {
  const id = negotiationId.value;
  if (id === null) return null;
  if (session.current?.role === "initiator") {
    return { to: `/n/${id}/manage`, icon: "settings", label: "协商设置", key: "manage" };
  }
  return { to: `/n/${id}/me/bottomlines`, icon: "shield", label: "我的底线", key: "bottomlines" };
});

async function copyInvite() {
  if (!inviteLink.value) return;
  try {
    await navigator.clipboard.writeText(inviteLink.value);
    showToast("邀请链接已复制，请发给每位成员");
  } catch {
    showToast("复制受限，请手动选择邀请链接复制");
  }
}
</script>

<template>
  <StageAtmosphere v-if="!immersive" />
  <TransitionOverlay />
  <PointerFollower />
  <div class="xp-shell">
    <ScrollProgress />
    <StageProgress />
    <StageReveal />
    <div v-if="sessionNotice.message" role="alert" class="xp-offline">
      <span>{{ sessionNotice.message }}</span>
      <button v-if="session.current" type="button" class="xp-btn xp-btn--small" @click="retrySaveIdentity">
        重试保存
      </button>
      <router-link v-if="sessionNotice.rejoinUrl" :to="sessionNotice.rejoinUrl" class="xp-btn xp-btn--small">
        重新加入
      </router-link>
    </div>

    <template v-if="negotiationId !== null">
      <header class="xp-header">
        <router-link to="/" class="xp-brand" aria-label="和议，返回首页">
          <StageMark />
          <span>和议<small>HEYI</small></span>
        </router-link>

        <nav class="xp-nav" aria-label="主要导航">
          <router-link
            v-for="(item, index) in navItems"
            :key="item.key"
            :to="item.to"
            :class="{ active: currentKey === item.key }"
            :aria-current="currentKey === item.key ? 'page' : undefined"
          >
            <span>{{ String(index + 1).padStart(2, "0") }}</span>
            {{ item.label }}
          </router-link>
        </nav>

        <div class="xp-header-right">
          <button
            v-if="member?.role === 'initiator' && inviteLink"
            type="button"
            class="xp-btn xp-btn--small xp-btn--ghost"
            @click="copyInvite"
          >
            邀请成员
          </button>
          <div v-if="member" class="xp-user">
            <div class="xp-avatar" aria-hidden="true">{{ member.displayName.slice(0, 1) }}</div>
            <span class="xp-user-name">
              <b>{{ member.displayName }}</b>
              <span>{{ member.role === "initiator" ? "发起者 · 同时参与作答" : "参与者" }}</span>
            </span>
          </div>
          <router-link v-else to="/" class="xp-status">去加入 ↗</router-link>
        </div>
      </header>

      <main id="main" class="xp-main" tabindex="-1">
        <router-view v-slot="{ Component }">
          <transition name="xp-route" mode="out-in">
            <component :is="Component" :key="`${String(route.name)}-${route.params.id ?? ''}`" />
          </transition>
        </router-view>
      </main>

      <nav class="xp-bottom-nav" aria-label="移动端主要导航">
        <router-link
          v-for="item in navItems.filter((entry) => ['board', 'answer', 'history'].includes(entry.key))"
          :key="item.key"
          :to="item.to"
          :class="{ active: currentKey === item.key }"
        >
          <AppIcon :name="item.icon" />
          <span>{{ item.label }}</span>
        </router-link>
        <router-link :to="`/n/${negotiationId}/members`" :class="{ active: currentKey === 'members' }">
          <AppIcon name="users" />
          <span>成员</span>
        </router-link>
        <router-link
          v-if="secondaryNav"
          :to="secondaryNav.to"
          :class="{ active: currentKey === secondaryNav.key }"
        >
          <AppIcon :name="secondaryNav.icon" />
          <span>{{ secondaryNav.label }}</span>
        </router-link>
      </nav>
    </template>

    <router-view v-else v-slot="{ Component }">
      <transition name="xp-route" mode="out-in">
        <component :is="Component" :key="route.fullPath" />
      </transition>
    </router-view>
  </div>
</template>