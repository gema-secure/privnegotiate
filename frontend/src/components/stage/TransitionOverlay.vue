<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

/**
 * Route transition overlay.
 *
 * A canvas of square cells sweeps in from alternating corners as the route
 * changes, holds while the new view mounts, then clears. It replaces the plain
 * fade with a geometric wipe that reads as one continuous move.
 *
 * The overlay never blocks input: it is pointer-events none, and it only draws
 * while a transition is in flight.
 */

const router = useRouter();
const canvas = ref<HTMLCanvasElement>();
const active = ref(false);

let frame = 0;
let looping = false;
let disposed = false;
let reduced = false;
let media: MediaQueryList | undefined;
const cover = ref(0);
const phase = ref<"idle" | "in" | "hold" | "out">("idle");
let released = false;let holdUntil = 0;
let holdDeadline = 0;
let lastTime = 0;
let width = 0;
let height = 0;
let dpr = 1;
let columns = 0;
let rows = 0;
let cell = 0;

const HOLD_MS = 120;
/** Cover and clear are linear so each phase has a predictable length. */
const IN_MS = 260;
const OUT_MS = 420;
/** Hard ceiling for the covered phase, so a missed router hook cannot wedge the overlay. */
const HOLD_MAX_MS = 700;

function resize() {
  const element = canvas.value;
  if (!element) return;
  width = window.innerWidth;
  height = window.innerHeight;
  dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  element.width = Math.floor(width * dpr);
  element.height = Math.floor(height * dpr);
  // Cell size scales with the viewport so the wipe reads the same on any screen.
  cell = Math.max(48, Math.min(110, Math.round(Math.min(width, height) / 9)));
  columns = Math.ceil(width / cell);
  rows = Math.ceil(height / cell);
}

function draw() {
  const element = canvas.value;
  const context = element?.getContext("2d");
  if (!element || !context) return;
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);
  const amount = cover.value;
  if (amount <= 0.001) return;

  context.fillStyle = "#f6f1e8";
  const span = columns + rows;
  for (let column = 0; column < columns; column += 1) {
    for (let row = 0; row < rows; row += 1) {
      // Diagonal wave: each cell starts later the further it is along the
      // anti-diagonal, so the wipe travels across the screen.
      const delay = (column + row) / span;
      const local = Math.max(0, Math.min(1, (amount - delay * 0.62) / 0.38));
      if (local <= 0) continue;
      const eased = local * local * (3 - 2 * local);
      const size = cell * eased;
      const originX = column * cell + cell / 2;
      const originY = row * cell + cell / 2;
      context.fillRect(originX - size / 2, originY - size / 2, size + 0.6, size + 0.6);
    }
  }
}

function tick(time: number) {
  if (disposed) {
    looping = false;
    return;
  }
  const delta = Math.min(50, time - (lastTime || time - 16));
  lastTime = time;

  if (phase.value === "in") {
    cover.value = Math.min(1, cover.value + delta / IN_MS);
    if (cover.value >= 1) {
      phase.value = "hold";
      holdUntil = time + HOLD_MS;
      holdDeadline = time + HOLD_MAX_MS;
    }
  } else if (phase.value === "hold") {
    // Clear once the new route has settled, or unconditionally at the deadline.
    if ((released && time >= holdUntil) || time >= holdDeadline) phase.value = "out";
  } else if (phase.value === "out") {
    // Linear clear with a fixed duration: an exponential tail took several
    // seconds to fall under the cut-off, which left the overlay technically
    // mounted long after it was visually gone.
    cover.value = Math.max(0, cover.value - delta / OUT_MS);
    if (cover.value <= 0) {
      cover.value = 0;
      phase.value = "idle";
      released = false;
      draw();
      active.value = false;
      looping = false;
      return;
    }
  }

  draw();
  frame = requestAnimationFrame(tick);
}

function ensureLoop() {
  // A single loop is owned by `looping`; a second navigation arriving mid-wipe
  // must not start a parallel loop, and a wipe restarted after the loop ended
  // must start one again.
  if (looping) return;
  looping = true;
  lastTime = 0;
  frame = requestAnimationFrame(tick);
}

function begin() {
  if (reduced || disposed) return;
  released = false;
  active.value = true;
  if (phase.value === "idle") {
    // The canvas may have been laid out while hidden; re-measure before the
    // first frame so the wipe covers the current viewport.
    resize();
  }
  phase.value = "in";
  ensureLoop();
}

function release() {
  released = true;
}

let removeBefore: (() => void) | undefined;
let removeAfter: (() => void) | undefined;

onMounted(() => {
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced = media.matches;
  resize();
  window.addEventListener("resize", resize, { passive: true });
  // Cover before the route changes, so the outgoing view is hidden while it
  // unmounts; release once the new view has mounted.
  removeBefore = router.beforeEach(() => {
    begin();
    return true;
  });
  removeAfter = router.afterEach(() => {
    window.setTimeout(release, 60);
  });
});

onBeforeUnmount(() => {
  disposed = true;
  looping = false;
  cancelAnimationFrame(frame);
  removeBefore?.();
  removeAfter?.();
  window.removeEventListener("resize", resize);
  media = undefined;
});
</script>

<template>
  <canvas
    ref="canvas"
    class="xp-transition-overlay"
    :style="{ display: active ? 'block' : 'none' }"
    aria-hidden="true"
  />
</template>

<style scoped>
.xp-transition-overlay {
  position: fixed;
  inset: 0;
  z-index: 200;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>
