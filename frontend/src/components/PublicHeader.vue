<script setup lang="ts">
import StageMark from "./stage/StageMark.vue";

withDefaults(defineProps<{ compact?: boolean }>(), { compact: false });
</script>

<template>
  <header class="xp-public-header">
    <router-link to="/" class="xp-brand" aria-label="和议，返回首页">
      <StageMark />
      <span>和议<small>HEYI</small></span>
    </router-link>
    <div class="xp-header-right">
      <router-link v-if="compact" to="/experience" class="xp-status">
        <i />交互预览 · 示例数据 ↗
      </router-link>
      <router-link v-else to="/" class="xp-btn xp-btn--ghost">返回首页</router-link>
    </div>
  </header>
</template>