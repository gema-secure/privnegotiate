<script setup lang="ts">
import { yuan } from "../format";
import type { ChatMessage } from "../chat/derive";

defineProps<{ message: ChatMessage }>();
</script>

<template>
  <div class="xp-message" :class="message.side">
    <div v-if="message.side === 'yi'" class="xp-msg-mark" aria-hidden="true">议</div>
    <div class="xp-msg-body">
      <div class="xp-msg-meta">
        <span v-if="message.round">ROUND {{ String(message.round).padStart(2, "0") }}</span>
        <span>{{ message.side === "yi" ? "小议" : "你" }}</span>
      </div>
      <template v-if="message.pending">
        <span class="xp-typing"><i /><i /><i /></span>
      </template>
      <p v-else class="xp-msg-text">{{ message.text }}</p>

      <div v-if="message.card" class="xp-chat-plan">
        <div class="xp-chat-plan-head">
          <span>PROPOSAL V{{ message.card.version }}</span>
          <span>{{ message.card.count }} / {{ message.card.exactCount }} 项</span>
        </div>
        <ol>
          <li v-for="(name, index) in message.card.names" :key="index">
            <span>{{ String(index + 1).padStart(2, "0") }}</span>
            <strong>{{ name }}</strong>
          </li>
        </ol>
        <div class="xp-chat-plan-foot">
          <span>合计</span>
          <span><b>¥{{ yuan(message.card.totalCents) }}</b> / ¥{{ yuan(message.card.budgetCents) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>