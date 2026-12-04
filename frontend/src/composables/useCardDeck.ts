import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  unref,
  watch,
  type Ref,
} from "vue";

export type CardDeckPhase = "gathered" | "spread" | "flipped";

export interface CardDeckState {
  index: number;
  isFront: boolean;
  reveal: number;
  rotation: number;
  offset: number;
}

export interface UseCardDeckOptions {
  count: number | Ref<number>;
  section: Ref<HTMLElement | null | undefined>;
  reduced: Ref<boolean>;
  maxSpread?: number;
  perCardStagger?: number;
}

function step(value: number): number {
  const t = Math.max(0, Math.min(1, value));
  return t * t * (3 - 2 * t);
}

export function useCardDeck(options: UseCardDeckOptions) {
  const count = computed(() => Math.max(0, unref(options.count)));
  const maxSpread = options.maxSpread ?? 0.55;
  const perCardStagger = options.perCardStagger ?? 0.055;
  const progress = ref(0);
  const overrides = ref<Record<string, boolean>>({});
  let target = 0;
  let frame = 0;
  let last = 0;
  let resizeObserver: ResizeObserver | undefined;

  const spread = computed(() =>
    options.reduced.value ? 1 : step(progress.value / maxSpread),
  );

  function reveal(index: number): number {
    if (options.reduced.value) return 1;
    return step((progress.value - 0.19 - index * perCardStagger) / 0.43);
  }

  const deck = computed<CardDeckState[]>(() => {
    const total = count.value;
    const center = (total - 1) / 2;
    return Array.from({ length: total }, (_, index) => {
      const override = overrides.value[String(index)];
      const value = reveal(index);
      return {
        index,
        isFront: override ?? value > 0.5,
        reveal: value,
        rotation: override === undefined ? (1 - value) * 180 : override ? 0 : 180,
        offset: index - center,
      };
    });
  });

  const phase = computed<CardDeckPhase>(() => {
    if (options.reduced.value) return "spread";
    if (Object.keys(overrides.value).length > 0) return "flipped";
    return progress.value < 0.08 ? "gathered" : "spread";
  });

  function toggleFlip(index: number) {
    const current = deck.value[index]?.isFront ?? true;
    overrides.value = { ...overrides.value, [String(index)]: !current };
  }

  function revealAll() {
    overrides.value = Object.fromEntries(
      Array.from({ length: count.value }, (_, index) => [String(index), true]),
    );
  }

  function readScroll() {
    const element = options.section.value;
    if (!element) return;
    const rect = element.getBoundingClientRect();
    target = Math.max(
      0,
      Math.min(1, -rect.top / Math.max(1, element.offsetHeight - window.innerHeight)),
    );
  }

  function tick(time: number) {
    const dt = Math.min(50, time - (last || time - 16));
    last = time;
    progress.value +=
      (target - progress.value) *
      (options.reduced.value ? 1 : 1 - Math.exp(-dt / 100));
    frame = requestAnimationFrame(tick);
  }

  function onVisibility() {
    if (document.hidden) {
      cancelAnimationFrame(frame);
      frame = 0;
      return;
    }
    if (frame) return;
    last = 0;
    frame = requestAnimationFrame(tick);
  }

  function goToProgress(value: number) {
    const element = options.section.value;
    if (!element) return;
    const clamped = Math.max(0, Math.min(1, value));
    const distance = Math.max(0, element.offsetHeight - window.innerHeight);
    window.scrollTo({
      top: window.scrollY + element.getBoundingClientRect().top + distance * clamped,
      behavior: options.reduced.value ? "instant" : "smooth",
    });
  }

  watch(
    () => count.value,
    () => {
      overrides.value = {};
    },
  );

  watch(options.section, (element) => {
    resizeObserver?.disconnect();
    if (!element) return;
    resizeObserver = new ResizeObserver(readScroll);
    resizeObserver.observe(element);
    readScroll();
  });

  onMounted(() => {
    readScroll();
    resizeObserver = new ResizeObserver(readScroll);
    if (options.section.value) resizeObserver.observe(options.section.value);
    window.addEventListener("scroll", readScroll, { passive: true });
    window.addEventListener("resize", readScroll);
    document.addEventListener("visibilitychange", onVisibility);
    frame = requestAnimationFrame(tick);
  });

  onBeforeUnmount(() => {
    cancelAnimationFrame(frame);
    resizeObserver?.disconnect();
    window.removeEventListener("scroll", readScroll);
    window.removeEventListener("resize", readScroll);
    document.removeEventListener("visibilitychange", onVisibility);
  });

  return {
    progress,
    spread,
    deck,
    phase,
    toggleFlip,
    revealAll,
    goToProgress,
  };
}