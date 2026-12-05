import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

export type ChapterPhase = "enter" | "hold" | "leave";

export interface ChapterState {
  activeId: string;
  index: number;
  progress: number;
  phase: ChapterPhase;
}

export interface UseScrollChoreographyOptions {
  sectionIds: string[];
  container?: Ref<HTMLElement | null>;
  reduced: Ref<boolean>;
}

export function useScrollChoreography(options: UseScrollChoreographyOptions) {
  const state = ref<ChapterState>({
    activeId: options.sectionIds[0] ?? "",
    index: 0,
    progress: 0,
    phase: "enter",
  });
  let frame = 0;
  let scheduled = false;

  function resolve(id: string): HTMLElement | null {
    const scope = options.container?.value;
    if (scope) {
      const marked = scope.querySelector<HTMLElement>(`[data-chapter-id="${id}"]`);
      if (marked) return marked;
      const byId = scope.querySelector<HTMLElement>(`#${CSS.escape(id)}`);
      if (byId) return byId;
    }
    return document.getElementById(id);
  }

  function measure() {
    scheduled = false;
    const ids = options.sectionIds;
    if (!ids.length) return;
    const elements = ids.map(resolve);
    const viewport = window.innerHeight;
    const line = viewport * 0.42;
    let index = elements.findIndex((element) => {
      if (!element) return false;
      const rect = element.getBoundingClientRect();
      return rect.top <= line && rect.bottom >= line;
    });
    if (index < 0) {
      let passed = -1;
      elements.forEach((element, position) => {
        if (!element) return;
        if (element.getBoundingClientRect().bottom < line) passed = position;
      });
      index = passed >= 0 ? passed : 0;
    }
    const activeElement = elements[index];
    let phase: ChapterPhase = "hold";
    if (!options.reduced.value && activeElement) {
      const rect = activeElement.getBoundingClientRect();
      if (rect.top > viewport * 0.55) phase = "enter";
      else if (rect.bottom < viewport * 0.75) phase = "leave";
    }
    const scrollable = Math.max(1, document.documentElement.scrollHeight - viewport);
    state.value = {
      activeId: ids[index] ?? ids[0],
      index,
      progress: Math.max(0, Math.min(1, window.scrollY / scrollable)),
      phase: options.reduced.value ? "hold" : phase,
    };
  }

  function schedule() {
    if (scheduled) return;
    scheduled = true;
    frame = requestAnimationFrame(measure);
  }

  function goToChapter(index: number) {
    const element = resolve(options.sectionIds[index] ?? "");
    if (!element) return;
    element.scrollIntoView({
      block: "start",
      behavior: options.reduced.value ? "instant" : "smooth",
    });
  }

  onMounted(() => {
    measure();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
  });

  onBeforeUnmount(() => {
    cancelAnimationFrame(frame);
    window.removeEventListener("scroll", schedule);
    window.removeEventListener("resize", schedule);
  });

  return { state, goToChapter };
}