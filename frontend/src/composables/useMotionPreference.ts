import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

export type WebglStatus = "ok" | "unavailable" | "failed";

export interface MotionCapability {
  reduced: boolean;
  webgl: WebglStatus;
}

function detectWebgl(): boolean {
  try {
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
    return Boolean(context);
  } catch {
    return false;
  }
}

export function useMotionPreference(): { capability: Ref<MotionCapability> } {
  const capability = ref<MotionCapability>({ reduced: false, webgl: "ok" });
  let media: MediaQueryList | undefined;

  function read() {
    capability.value = {
      reduced: media?.matches ?? false,
      webgl: capability.value.webgl,
    };
  }

  onMounted(() => {
    media = window.matchMedia("(prefers-reduced-motion: reduce)");
    capability.value = {
      reduced: media.matches,
      webgl: detectWebgl() ? "ok" : "unavailable",
    };
    media.addEventListener("change", read);
  });

  onBeforeUnmount(() => {
    media?.removeEventListener("change", read);
  });

  return { capability };
}