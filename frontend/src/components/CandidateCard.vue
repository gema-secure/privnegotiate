<script setup lang="ts">
import { computed } from "vue";
import type { Candidate } from "../types";
import { yuan } from "../format";
import { iconForCategory } from "../scenario";
import AppIcon from "./AppIcon.vue";
import AttributeChips from "./AttributeChips.vue";

const props = withDefaults(
  defineProps<{
    candidate: Candidate;
    badge?: string;
    tone?: "recommended" | "excluded" | "normal";
    selectable?: boolean;
    accepted?: boolean;
    isTop?: boolean;
  }>(),
  {
    badge: "",
    tone: "normal",
    selectable: false,
    accepted: false,
    isTop: false,
  },
);

const emit = defineEmits<{
  (event: "toggle", candidateId: string): void;
  (event: "top", candidateId: string): void;
}>();

const accents = [
  { art: "#d8cde8", ink: "#6b5a80" },
  { art: "#e3ac72", ink: "#8a6a4b" },
  { art: "#c9dbc9", ink: "#456b49" },
];

const accent = computed(() => {
  const key = `${props.candidate.category}${props.candidate.name}`;
  let hash = 0;
  for (let index = 0; index < key.length; index += 1) hash = (hash * 31 + key.charCodeAt(index)) % 997;
  return accents[hash % accents.length];
});

const optionIcon = computed(() => iconForCategory(props.candidate.category, props.candidate.name));
</script>

<template>
  <article
    class="xp-dish"
    :class="{
      'xp-dish--select': selectable,
      'is-selected': selectable && accepted,
      'is-excluded': tone === 'excluded',
      'is-top': selectable && isTop,
    }"
    :style="{ '--xp-dish-art': accent.art, '--xp-dish-ink': accent.ink }"
    @click="selectable && emit('toggle', candidate.candidate_id)"
  >
    <div class="xp-dish-art">
      <span class="xp-dish-glyph"><AppIcon :name="optionIcon" :size="28" /></span>
      <span v-if="badge" class="xp-dish-badge">{{ badge }}</span>
    </div>
    <div class="xp-dish-body">
      <span class="xp-dish-category">{{ candidate.category }}</span>
      <div class="xp-dish-name">{{ candidate.name }}</div>
      <AttributeChips :attributes="candidate.attributes" compact :max="3" />
      <div class="xp-dish-foot">
        <span class="xp-dish-price">{{ yuan(candidate.cost_cents) }}</span>
        <span class="xp-tag">{{ tone === "recommended" ? "推荐" : "候选" }}</span>
      </div>
      <template v-if="selectable">
        <div class="xp-dish-actions">
          <label class="xp-dish-check" @click.stop>
            <input
              type="checkbox"
              :checked="accepted"
              @change="emit('toggle', candidate.candidate_id)"
            />
            <span>这个我能接受</span>
          </label>
          <label class="xp-dish-top" :class="{ 'is-off': !accepted }" @click.stop>
            <input
              type="radio"
              name="top-choice"
              :checked="isTop"
              :disabled="!accepted"
              @change="emit('top', candidate.candidate_id)"
            />
            <AppIcon name="star" :size="13" />
            本轮最想要
          </label>
        </div>
      </template>
    </div>
  </article>
</template>