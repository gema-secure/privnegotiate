import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

/**
 * Scroll stage engine.
 *
 * One shared rAF loop drives every registered element, so a page with many
 * scroll-driven blocks still costs a single frame callback. Each registered
 * element receives CSS custom properties that describe where it sits relative
 * to the viewport, which lets blocks animate continuously from scroll position
 * instead of firing a one-shot reveal.
 *
 * The velocity model follows the decay used by Lusion's WebGL-Scroll-Sync
 * example: strength decays exponentially each frame and is re-fed by the
 * current scroll delta, so a fast flick peaks and then settles on its own.
 */

export type StageState = "before" | "in" | "after";

export interface StageSnapshot {
  scrollY: number;
  /** Global scroll progress, 0 at top and 1 at the bottom. */
  progress: number;
  /** Signed scroll velocity, normalised to roughly -1..1. */
  velocity: number;
  /** Unsigned velocity, 0..1. */
  speed: number;
  direction: 1 | -1 | 0;
}

export interface StageRegistration {
  el: HTMLElement;
  /** Multiplier applied to the written `--stage-off` value. */
  parallax?: number;
}

interface TrackedElement {
  el: HTMLElement;
  parallax: number;
  enter: number;
  through: number;
  off: number;
  state: StageState | "";
}

const VELOCITY_DECAY = 8;
const VELOCITY_GAIN = 9;
const VELOCITY_CAP = 1;
const EPSILON = 0.0015;

function clamp01(value: number): number {
  return value < 0 ? 0 : value > 1 ? 1 : value;
}

const tracked = new Set<TrackedElement>();
const listeners = new Set<(snapshot: StageSnapshot) => void>();
const snapshot = ref<StageSnapshot>({
  scrollY: 0,
  progress: 0,
  velocity: 0,
  speed: 0,
  direction: 0,
});

let frame = 0;
let running = false;
let lastTime = 0;
let lastScrollY = 0;
let strength = 0;
let reduced = false;
let media: MediaQueryList | undefined;
let refCount = 0;

function writeVars(entry: TrackedElement) {
  const style = entry.el.style;
  style.setProperty("--stage-enter", entry.enter.toFixed(4));
  style.setProperty("--stage-through", entry.through.toFixed(4));
  style.setProperty("--stage-off", (entry.off * entry.parallax).toFixed(4));
  if (entry.state) entry.el.dataset.stage = entry.state;
}

function settle() {
  for (const entry of tracked) {
    entry.enter = 1;
    entry.through = 1;
    entry.off = 0;
    entry.state = "in";
    writeVars(entry);
  }
  snapshot.value = { scrollY: window.scrollY, progress: 0, velocity: 0, speed: 0, direction: 0 };
}

function measure() {
  const viewport = window.innerHeight || 1;
  for (const entry of tracked) {
    const rect = entry.el.getBoundingClientRect();
    const enter = clamp01((viewport - rect.top) / viewport);
    const through = clamp01((viewport - rect.top) / (viewport + rect.height || 1));
    const off = (rect.top + rect.height / 2 - viewport / 2) / viewport;
    const state: StageState = rect.top >= viewport ? "before" : rect.bottom <= 0 ? "after" : "in";
    if (
      Math.abs(enter - entry.enter) < EPSILON &&
      Math.abs(through - entry.through) < EPSILON &&
      Math.abs(off - entry.off) < EPSILON &&
      state === entry.state
    ) {
      continue;
    }
    entry.enter = enter;
    entry.through = through;
    entry.off = off;
    entry.state = state;
    writeVars(entry);
  }
}

function tick(time: number) {
  if (!running) return;
  frame = requestAnimationFrame(tick);

  const delta = Math.min(50, time - (lastTime || time - 16));
  lastTime = time;

  const scrollY = window.scrollY;
  const scrollDelta = scrollY - lastScrollY;
  lastScrollY = scrollY;

  // Same shape as the reference example: decay, then add the current delta.
  strength *= Math.exp((-delta / 1000) * VELOCITY_DECAY);
  strength += Math.min((Math.abs(scrollDelta) * VELOCITY_GAIN) / window.innerHeight, VELOCITY_CAP);
  const speed = Math.min(1, strength);
  const velocity = scrollDelta === 0 ? 0 : Math.sign(scrollDelta) * speed;

  const scrollable = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  const next: StageSnapshot = {
    scrollY,
    progress: clamp01(scrollY / scrollable),
    velocity,
    speed,
    direction: scrollDelta > 0 ? 1 : scrollDelta < 0 ? -1 : 0,
  };
  snapshot.value = next;
  document.documentElement.style.setProperty("--stage-velocity", velocity.toFixed(4));
  document.documentElement.style.setProperty("--stage-speed", speed.toFixed(4));

  measure();
  for (const listener of listeners) listener(next);
}

function start() {
  if (running) return;
  running = true;
  lastTime = 0;
  lastScrollY = window.scrollY;
  frame = requestAnimationFrame(tick);
}

function stop() {
  running = false;
  cancelAnimationFrame(frame);
}

function onVisibility() {
  if (document.hidden) stop();
  else if (refCount > 0 && !reduced) start();
}

function onMotionChange() {
  reduced = media?.matches ?? false;
  if (reduced) {
    stop();
    settle();
  } else if (refCount > 0) {
    start();
  }
}

function acquire() {
  refCount += 1;
  if (refCount > 1) return;
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced = media.matches;
  media.addEventListener("change", onMotionChange);
  document.addEventListener("visibilitychange", onVisibility);
  window.addEventListener("resize", measure, { passive: true });
  if (reduced) settle();
  else start();
}

function release() {
  refCount = Math.max(0, refCount - 1);
  if (refCount > 0) return;
  stop();
  media?.removeEventListener("change", onMotionChange);
  media = undefined;
  document.removeEventListener("visibilitychange", onVisibility);
  window.removeEventListener("resize", measure);
}

/** Register an element for continuous scroll-driven CSS variables. */
export function registerStage(registration: StageRegistration): () => void {
  const entry: TrackedElement = {
    el: registration.el,
    parallax: registration.parallax ?? 1,
    enter: -1,
    through: -1,
    off: 0,
    state: "",
  };
  tracked.add(entry);
  if (reduced) {
    entry.enter = 1;
    entry.through = 1;
    entry.state = "in";
    writeVars(entry);
  } else {
    measure();
  }
  return () => {
    tracked.delete(entry);
  };
}

/** Subscribe to the shared scroll snapshot. Returns an unsubscribe function. */
export function subscribeStage(listener: (snapshot: StageSnapshot) => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useScrollStage() {
  onMounted(acquire);
  onBeforeUnmount(release);
  return { snapshot };
}

/**
 * Track one element and expose its live progress as refs.
 * Use this when a block needs values in JavaScript rather than CSS.
 */
export function useStageElement(el: Ref<HTMLElement | null | undefined>, parallax = 1) {
  const enter = ref(0);
  const through = ref(0);
  const off = ref(0);
  const state = ref<StageState>("before");
  let dispose: (() => void) | undefined;
  let unsubscribe: (() => void) | undefined;

  onMounted(() => {
    if (!el.value) return;
    dispose = registerStage({ el: el.value, parallax });
    unsubscribe = subscribeStage(() => {
      const rect = el.value?.getBoundingClientRect();
      if (!rect) return;
      const viewport = window.innerHeight || 1;
      enter.value = clamp01((viewport - rect.top) / viewport);
      through.value = clamp01((viewport - rect.top) / (viewport + rect.height || 1));
      off.value = (rect.top + rect.height / 2 - viewport / 2) / viewport;
      state.value = rect.top >= viewport ? "before" : rect.bottom <= 0 ? "after" : "in";
    });
  });

  onBeforeUnmount(() => {
    dispose?.();
    unsubscribe?.();
  });

  return { enter, through, off, state };
}
