<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

/**
 * Pointer follower.
 *
 * A soft ring trails the cursor with a slight lag and tightens over
 * interactive elements. It is decorative only: the native cursor is never
 * hidden, and the ring ignores pointer events.
 */

const ring = ref<HTMLDivElement>();
const visible = ref(false);
const pressed = ref(false);
const overInteractive = ref(false);

let frame = 0;
let targetX = 0;
let targetY = 0;
let currentX = 0;
let currentY = 0;
let media: MediaQueryList | undefined;
let reduced = false;

const INTERACTIVE = "a, button, input, select, textarea, summary, [role='button']";

function onPointerMove(event: PointerEvent) {
  if (event.pointerType === "touch") return;
  targetX = event.clientX;
  targetY = event.clientY;
  if (!visible.value) {
    currentX = targetX;
    currentY = targetY;
    visible.value = true;
  }
  const element = event.target as HTMLElement | null;
  overInteractive.value = Boolean(element?.closest(INTERACTIVE));
}

function onPointerDown() {
  pressed.value = true;
}

function onPointerUp() {
  pressed.value = false;
}

function onPointerLeave() {
  visible.value = false;
}

function onWindowBlur() {
  visible.value = false;
  pressed.value = false;
}

function tick() {
  frame = requestAnimationFrame(tick);
  currentX += (targetX - currentX) * 0.2;
  currentY += (targetY - currentY) * 0.2;
  if (ring.value) {
    ring.value.style.transform = `translate3d(${currentX.toFixed(1)}px, ${currentY.toFixed(1)}px, 0)`;
  }
}

function onMotionChange() {
  reduced = media?.matches ?? false;
  if (reduced) {
    cancelAnimationFrame(frame);
    visible.value = false;
  } else {
    frame = requestAnimationFrame(tick);
  }
}

onMounted(() => {
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced = media.matches;
  // 没有精确指针（触屏、远程桌面、无鼠标）时不启用，圆环只会停在无意义的位置。
  if (reduced || !window.matchMedia("(pointer: fine)").matches) return;
  media.addEventListener("change", onMotionChange);
  window.addEventListener("pointermove", onPointerMove, { passive: true });
  window.addEventListener("pointerdown", onPointerDown, { passive: true });
  window.addEventListener("pointerup", onPointerUp, { passive: true });
  // pointerleave 不冒泡，必须挂在根元素上；再补 window blur，覆盖切窗口/截图工具等场景。
  document.documentElement.addEventListener("pointerleave", onPointerLeave);
  document.documentElement.addEventListener("mouseleave", onPointerLeave);
  window.addEventListener("blur", onWindowBlur);
  frame = requestAnimationFrame(tick);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(frame);
  media?.removeEventListener("change", onMotionChange);
  window.removeEventListener("pointermove", onPointerMove);
  window.removeEventListener("pointerdown", onPointerDown);
  window.removeEventListener("pointerup", onPointerUp);
  document.documentElement.removeEventListener("pointerleave", onPointerLeave);
  document.documentElement.removeEventListener("mouseleave", onPointerLeave);
  window.removeEventListener("blur", onWindowBlur);
});
</script>

<template>
  <div
    v-show="visible"
    ref="ring"
    class="xp-cursor"
    :class="{ 'is-interactive': overInteractive, 'is-pressed': pressed }"
    aria-hidden="true"
  />
</template>

<style scoped>
.xp-cursor {
  position: fixed;
  top: 0;
  left: 0;
  z-index: 190;
  width: 30px;
  height: 30px;
  margin: -15px 0 0 -15px;
  border: 1px solid rgba(192, 92, 56, 0.42);
  border-radius: 50%;
  background: rgba(192, 92, 56, 0.05);
  pointer-events: none;
  transition:
    width 0.28s var(--xp-ease),
    height 0.28s var(--xp-ease),
    margin 0.28s var(--xp-ease),
    border-color 0.28s ease,
    background 0.28s ease;
  will-change: transform;
}

.xp-cursor.is-interactive {
  width: 46px;
  height: 46px;
  margin: -23px 0 0 -23px;
  border-color: rgba(192, 92, 56, 0.72);
  background: rgba(192, 92, 56, 0.09);
}

.xp-cursor.is-pressed {
  width: 24px;
  height: 24px;
  margin: -12px 0 0 -12px;
  border-color: rgba(227, 172, 114, 0.8);
}

@media (hover: none), (prefers-reduced-motion: reduce) {
  .xp-cursor {
    display: none;
  }
}
</style>
