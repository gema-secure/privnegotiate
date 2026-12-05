<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "./AppIcon.vue";
import AttributeChips from "./AttributeChips.vue";
import type { Candidate, MyPendingAttributeCheck } from "../types";

const props = defineProps<{
  checks: MyPendingAttributeCheck[];
  candidates: Candidate[];
}>();

const candidateMap = computed(() => new Map(props.candidates.map((item) => [item.candidate_id, item])));

function requirementText(check: MyPendingAttributeCheck): string {
  const parts: string[] = [];
  if (check.category) parts.push(`类别「${check.category}」`);
  if (check.attribute_keys.length) parts.push(`属性「${check.attribute_keys.join("、")}」`);
  return parts.length ? parts.join("且") : "你设定的替代条件";
}

function unconfirmed(check: MyPendingAttributeCheck): Candidate[] {
  return check.unconfirmed_candidate_ids
    .map((id) => candidateMap.value.get(id))
    .filter((item): item is Candidate => item !== undefined);
}
</script>

<template>
  <section v-if="checks.length" class="xp-panel xp-pending">
    <div class="xp-panel-head">
      <div>
        <span class="xp-kicker">UNCONFIRMED FACTS</span>
        <h2 class="xp-mt-12">属性待确认 · {{ checks.length }} 项</h2>
        <p>这里只显示你自己的替代要求；其他成员的约束不会出现在这里。</p>
      </div>
      <span class="xp-tag xp-tag--peach">未知 = 待确认</span>
    </div>

    <article v-for="check in checks" :key="check.constraint_id" class="xp-concern">
      <div class="xp-between xp-wrap">
        <strong class="xp-strong">替代要求：至少 {{ check.required_count }} 项满足{{ requirementText(check) }}</strong>
        <span class="xp-label">已确认 {{ check.confirmed_count }} / {{ check.required_count }} 项</span>
      </div>
      <p class="xp-hint xp-mt-12">
        目前只有 {{ check.confirmed_count }} 项能确认满足，另有
        {{ check.unconfirmed_candidate_ids.length }} 项的相关属性还没有事实依据。
        未知会按未知保留——既不算满足，也不会被当作不含。
      </p>
      <div class="xp-pending-list">
        <div v-for="item in unconfirmed(check)" :key="item.candidate_id" class="xp-pending-item">
          <span><AppIcon name="warning" :size="12" />{{ item.name }}</span>
          <AttributeChips :attributes="item.attributes" compact :max="3" dark />
        </div>
      </div>
      <p class="xp-hint xp-mt-12">待发起者在管理中补充属性事实后，这里会自动更新；在此之前不会用猜测替代事实。</p>
    </article>
    <p class="xp-hint xp-mt-16">若属性确实无法确认，可回到「我的底线」调整替代要求，或保留现状等待补充。</p>
  </section>
</template>