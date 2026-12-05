import type { Directive, DirectiveBinding } from "vue";
import { registerStage } from "../composables/useScrollStage";

/**
 * `v-stage` marks an element as scroll-driven.
 *
 * The element receives `--stage-enter`, `--stage-through`, `--stage-off` and a
 * `data-stage` state attribute, updated every frame from the shared scroll
 * loop. Optional value sets the parallax multiplier for `--stage-off`.
 *
 *   <section v-stage>...</section>
 *   <div v-stage="0.4">...</div>
 */
function mount(el: HTMLElement, binding: DirectiveBinding<number | undefined>) {
  const parallax = typeof binding.value === "number" ? binding.value : 1;
  (el as HTMLElement & { __stageDispose?: () => void }).__stageDispose = registerStage({ el, parallax });
}

function unmount(el: HTMLElement) {
  (el as HTMLElement & { __stageDispose?: () => void }).__stageDispose?.();
  delete (el as HTMLElement & { __stageDispose?: () => void }).__stageDispose;
}

export const stageDirective: Directive<HTMLElement, number | undefined> = {
  mounted: mount,
  unmounted: unmount,
};
