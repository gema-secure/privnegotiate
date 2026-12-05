<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    text: string;
    as?: string;
    delay?: number;
    stagger?: number;
  }>(),
  { as: "span", delay: 0, stagger: 26 },
);

interface Line {
  chars: string[];
  /** Index of this line's first character in the whole text. */
  start: number;
}

/**
 * Lines and their character offsets are derived, not accumulated.
 * A mutable counter in the template made the compiler treat it as a ref and
 * throw at render time; deriving the offset keeps the stagger deterministic
 * across re-renders as well.
 */
const lines = computed<Line[]>(() => {
  let start = 0;
  return props.text.split("\n").map((line) => {
    const chars = Array.from(line);
    const entry = { chars, start };
    start += chars.length;
    return entry;
  });
});

function charDelay(line: Line, charIndex: number): string {
  return `${props.delay + (line.start + charIndex) * props.stagger}ms`;
}
</script>

<template>
  <component :is="as" class="xp-split" :aria-label="text">
    <span
      v-for="(line, lineIndex) in lines"
      :key="lineIndex"
      class="xp-split-line"
      aria-hidden="true"
    >
      <span
        v-for="(char, charIndex) in line.chars"
        :key="charIndex"
        class="xp-split-char"
        :style="{ '--xp-char-delay': charDelay(line, charIndex) }"
      >{{ char === " " ? "\u00a0" : char }}</span>
      <br v-if="lineIndex < lines.length - 1" />
    </span>
  </component>
</template>
