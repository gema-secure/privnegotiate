import { ref, unref, type Ref } from "vue";

export interface UseHoverTiltOptions {
  max?: number;
  reduced?: Ref<boolean>;
}

export function useHoverTilt(options: UseHoverTiltOptions = {}) {
  const max = options.max ?? 12;
  const tiltX = ref(0);
  const tiltY = ref(0);

  function reset() {
    tiltX.value = 0;
    tiltY.value = 0;
  }

  function onPointerMove(event: PointerEvent, el: HTMLElement) {
    if (event.pointerType === "touch" || unref(options.reduced ?? false)) {
      reset();
      return;
    }
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    tiltX.value = -((event.clientY - rect.top - rect.height / 2) / rect.height) * max;
    tiltY.value = ((event.clientX - rect.left - rect.width / 2) / rect.width) * max;
  }

  return { tiltX, tiltY, onPointerMove, reset };
}