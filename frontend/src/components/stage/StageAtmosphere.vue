<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import type * as Three from "three";
import { subscribeStage } from "../../composables/useScrollStage";

type ThreeModule = typeof import("three");

const canvas = ref<HTMLCanvasElement>();
/** WebGL unavailable: the CSS glow layers stay, the canvas is hidden. */
const failed = ref(false);
let THREE: ThreeModule;
let renderer: Three.WebGLRenderer | undefined;
let scene: Three.Scene | undefined;
let camera: Three.PerspectiveCamera | undefined;
let target: Three.WebGLRenderTarget | undefined;
let postScene: Three.Scene | undefined;
let postCamera: Three.OrthographicCamera | undefined;
let postMaterial: Three.ShaderMaterial | undefined;
let dust: Three.Points | undefined;
let ringGroup: Three.Group | undefined;
const shards: Three.Mesh[] = [];
let frame = 0;
let disposed = false;
let running = true;
let reduced = false;
let pointerX = 0;
let pointerY = 0;
let targetX = 0;
let targetY = 0;
let ripple = 0;
let rippleX = 0.5;
let rippleY = 0.5;
let scrollProgress = 0;
let scrollSpeed = 0;
let unsubscribeStage: (() => void) | undefined;
let lastTime = 0;
let media: MediaQueryList | undefined;

function disposeObject(item: Three.Object3D) {
  item.traverse((child) => {
    if (child instanceof THREE.Mesh || child instanceof THREE.Line || child instanceof THREE.Points) {
      child.geometry.dispose();
      const material = child.material as Three.Material | Three.Material[];
      if (Array.isArray(material)) material.forEach((entry) => entry.dispose());
      else material.dispose();
    }
  });
}

function buildRing(rx: number, ry: number, color: number, opacity: number, tiltX: number, tiltY: number) {
  const curve = new THREE.EllipseCurve(0, 0, rx, ry, 0, Math.PI * 2, false, 0);
  const points = curve.getPoints(160).map((point) => new THREE.Vector3(point.x, point.y, 0));
  const geometry = new THREE.BufferGeometry().setFromPoints(points);
  const material = new THREE.LineBasicMaterial({
    color,
    transparent: true,
    opacity,
    depthWrite: false,
    // Additive blending washes out on the light paper ground; normal blending
    // keeps the ring lines readable.
    blending: THREE.NormalBlending,
  });
  const line = new THREE.LineLoop(geometry, material);
  line.rotation.x = tiltX;
  line.rotation.y = tiltY;
  return line;
}

async function init() {
  if (!canvas.value || renderer) return;
  try {
    THREE = await import("three");
  } catch {
    failed.value = true;
    return;
  }
  if (disposed || !canvas.value) return;
  media = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced = media.matches;

  const width = window.innerWidth;
  const height = window.innerHeight;
  const dpr = Math.min(window.devicePixelRatio || 1, 1.6);

  try {
    renderer = new THREE.WebGLRenderer({ canvas: canvas.value, antialias: false, alpha: false, powerPreference: "high-performance" });
  } catch {
    // No WebGL on this device: fall back to the CSS glow layers only.
    failed.value = true;
    renderer = undefined;
    return;
  }
  renderer.setPixelRatio(dpr);
  renderer.setSize(width, height, false);
  renderer.setClearColor(0xf6f1e8, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0xf6f1e8, 0.025);
  camera = new THREE.PerspectiveCamera(48, width / height, 0.1, 180);
  camera.position.set(0, 0, 18);

  scene.add(new THREE.HemisphereLight(0xfff6e8, 0xe8dccb, 1.5));
  const key = new THREE.DirectionalLight(0xfff1dc, 2.0);
  key.position.set(-10, 16, 12);
  scene.add(key);
  const warm = new THREE.PointLight(0xe3ac72, 34, 42, 2);
  warm.position.set(13, -5, 4);
  scene.add(warm);
  const cool = new THREE.PointLight(0xc05c38, 26, 38, 2);
  cool.position.set(-14, 8, -5);
  scene.add(cool);

  const count = width < 720 ? 700 : 1500;
  const positions = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  const sizes = new Float32Array(count);
  const seeds = new Float32Array(count);
  // Ink-on-paper particles: dark enough to read against the light ground.
  const palette = [
    new THREE.Color(0xc05c38),
    new THREE.Color(0x8a6a4a),
    new THREE.Color(0x5c8260),
    new THREE.Color(0x6e6357),
  ];
  for (let index = 0; index < count; index += 1) {
    const angle = Math.random() * Math.PI * 2;
    const radius = 4 + Math.pow(Math.random(), 0.72) * 28;
    positions[index * 3] = Math.cos(angle) * radius;
    positions[index * 3 + 1] = (Math.random() - 0.5) * 26;
    positions[index * 3 + 2] = Math.sin(angle) * radius - 10 - Math.random() * 10;
    const color = palette[Math.random() < 0.46 ? 0 : Math.random() < 0.72 ? 1 : Math.random() < 0.9 ? 2 : 3];
    colors[index * 3] = color.r;
    colors[index * 3 + 1] = color.g;
    colors[index * 3 + 2] = color.b;
    sizes[index] = 0.45 + Math.random() * 1.4;
    seeds[index] = Math.random();
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("aColor", new THREE.BufferAttribute(colors, 3));
  geometry.setAttribute("aSize", new THREE.BufferAttribute(sizes, 1));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
  const dustMaterial = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uScroll: { value: 0 },
      uDpr: { value: dpr },
    },
    vertexShader: `
      attribute float aSize;
      attribute float aSeed;
      attribute vec3 aColor;
      uniform float uTime;
      uniform float uScroll;
      uniform float uDpr;
      varying vec3 vColor;
      varying float vAlpha;
      void main() {
        vec3 p = position;
        float drift = uTime * 0.16;
        p.x += sin(aSeed * 6.2831 + drift + p.y * 0.13) * 0.55;
        p.y += cos(aSeed * 4.71 + drift * 0.72 + p.x * 0.11) * 0.42;
        p.z += sin(aSeed * 9.42 + drift * 0.4) * 0.3;
        p *= 1.0 + uScroll * 0.09;
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_PointSize = clamp(aSize * 86.0 * uDpr / max(4.0, -mv.z), 0.8, 4.2);
        gl_Position = projectionMatrix * mv;
        vColor = aColor;
        vAlpha = smoothstep(88.0, 4.0, -mv.z) * 0.5;
      }
    `,
    fragmentShader: `
      varying vec3 vColor;
      varying float vAlpha;
      void main() {
        float d = length(gl_PointCoord - vec2(0.5)) * 2.0;
        if (d > 1.0) discard;
        float alpha = pow(1.0 - d, 1.7) * vAlpha;
        gl_FragColor = vec4(vColor, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    // Additive blending vanishes on a light ground; normal blending keeps the
    // particles readable as ink on paper.
    blending: THREE.NormalBlending,
  });
  dust = new THREE.Points(geometry, dustMaterial);
  dust.frustumCulled = false;
  scene.add(dust);

  ringGroup = new THREE.Group();
  ringGroup.position.set(0, 0, -6);
  ringGroup.add(buildRing(14, 5.4, 0xc05c38, 0.26, -0.72, 0.28));
  ringGroup.add(buildRing(10.6, 4.2, 0x5c8260, 0.2, 0.54, -0.5));
  ringGroup.add(buildRing(17.2, 6.5, 0x8a6a4a, 0.16, 1.1, 0.1));
  scene.add(ringGroup);

  const shardGeometry = new THREE.IcosahedronGeometry(0.9, 0);
  const shardMaterial = new THREE.MeshStandardMaterial({
    color: 0xe9dfd0,
    roughness: 0.5,
    metalness: 0.12,
    emissive: 0xd8cbb8,
    emissiveIntensity: 0.4,
  });
  const edgeMaterial = new THREE.LineBasicMaterial({
    color: 0xc05c38,
    transparent: true,
    opacity: 0.3,
    depthWrite: false,
  });
  for (let index = 0; index < 9; index += 1) {
    const shard = new THREE.Mesh(shardGeometry, shardMaterial);
    const scale = 0.3 + Math.random() * 1.15;
    shard.scale.set(scale, scale * (0.6 + Math.random()), scale);
    shard.position.set((Math.random() - 0.5) * 28, (Math.random() - 0.5) * 18, -8 - Math.random() * 10);
    shard.rotation.set(Math.random() * Math.PI, Math.random() * Math.PI, Math.random() * Math.PI);
    shard.userData = { speed: 0.12 + Math.random() * 0.18, phase: Math.random() * 6.28 };
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(shardGeometry), edgeMaterial);
    shard.add(edges);
    shards.push(shard);
    scene.add(shard);
  }

  target = new THREE.WebGLRenderTarget(Math.floor(width * dpr), Math.floor(height * dpr), {
    depthBuffer: true,
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
  });
  postScene = new THREE.Scene();
  postCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  postMaterial = new THREE.ShaderMaterial({
    uniforms: {
      tDiffuse: { value: target.texture },
      uTime: { value: 0 },
      uRipple: { value: 0 },
      uPointer: { value: new THREE.Vector2(0.5, 0.5) },
      uScroll: { value: 0 },
      uSpeed: { value: 0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
    fragmentShader: `
      varying vec2 vUv;
      uniform sampler2D tDiffuse;
      uniform float uTime;
      uniform float uRipple;
      uniform vec2 uPointer;
      uniform float uScroll;
      uniform float uSpeed;
      void main() {
        vec2 uv = vUv;
        float d = distance(uv, uPointer);
        vec2 dir = (uv - uPointer) / max(d, 0.0001);
        float wave = sin(d * 44.0 - uTime * 4.0) * uRipple * exp(-d * 7.0) * 0.012;
        uv += dir * wave;
        // Scrolling fast smears the frame along the vertical axis and widens
        // the colour split, so motion is felt in the background as well.
        float streak = uSpeed * 0.016 * sin(uv.y * 90.0 + uTime * 3.0);
        uv.y += streak;
        float ca = 0.0008 + d * 0.0016 + uSpeed * 0.0052;
        vec3 color;
        color.r = texture2D(tDiffuse, uv + vec2(ca, 0.0)).r;
        color.g = texture2D(tDiffuse, uv).g;
        color.b = texture2D(tDiffuse, uv - vec2(ca, 0.0)).b;
        float vig = smoothstep(1.05, 0.28, length(vUv - 0.5));
        // A light ground needs only a whisper of vignette; the old 0.5 floor
        // crushed the paper colour to grey.
        color *= 0.93 + 0.07 * vig;
        color += (fract(sin(dot(vUv * vec2(1120.0, 820.0) + uTime, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.012;
        color -= uScroll * 0.008;
        gl_FragColor = vec4(color, 1.0);
      }
    `,
    depthWrite: false,
    depthTest: false,
  });
  postScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), postMaterial));

  resize();
  window.addEventListener("resize", resize);
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("pointermove", onPointer, { passive: true });
  window.addEventListener("pointerdown", onPointerDown, { passive: true });
  document.addEventListener("visibilitychange", onVisibility);
  unsubscribeStage = subscribeStage((snapshot) => {
    scrollProgress = snapshot.progress;
    scrollSpeed = snapshot.speed;
  });

  if (reduced) renderOnce();
  else frame = requestAnimationFrame(tick);
}

function onPointer(event: PointerEvent) {
  targetX = event.clientX / window.innerWidth - 0.5;
  targetY = event.clientY / window.innerHeight - 0.5;
  rippleX = event.clientX / window.innerWidth;
  rippleY = 1 - event.clientY / window.innerHeight;
  ripple = Math.min(1, ripple + 0.34);
}

function onPointerDown(event: PointerEvent) {
  onPointer(event);
  ripple = 1;
}

function onScroll() {
  const max = document.documentElement.scrollHeight - window.innerHeight;
  scrollProgress = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
}

function onVisibility() {
  running = !document.hidden;
  if (running && !reduced) frame = requestAnimationFrame(tick);
  else cancelAnimationFrame(frame);
}
function resize() {
  if (!renderer || !camera || !target || !postMaterial) return;
  const width = window.innerWidth;
  const height = window.innerHeight;
  const dpr = Math.min(window.devicePixelRatio || 1, 1.6);
  renderer.setPixelRatio(dpr);
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  target.setSize(Math.floor(width * dpr), Math.floor(height * dpr));
  if (dust) (dust.material as Three.ShaderMaterial).uniforms.uDpr.value = dpr;
}

function renderOnce() {
  if (!renderer || !scene || !camera || !target || !postScene || !postCamera) return;
  renderer.setRenderTarget(target);
  renderer.render(scene, camera);
  renderer.setRenderTarget(null);
  renderer.render(postScene, postCamera);
}

function tick(time: number) {
  if (disposed || !renderer || !scene || !camera || !target || !postScene || !postCamera || !postMaterial) return;
  if (!running) return;
  frame = requestAnimationFrame(tick);
  const delta = Math.min(50, time - (lastTime || time - 16));
  lastTime = time;
  pointerX += (targetX - pointerX) * (1 - Math.exp(-delta / 160));
  pointerY += (targetY - pointerY) * (1 - Math.exp(-delta / 160));
  ripple *= Math.exp(-delta / 380);

  if (dust) {
    const material = dust.material as Three.ShaderMaterial;
    material.uniforms.uTime.value = time / 1000;
    material.uniforms.uScroll.value = scrollProgress;
  }
  if (ringGroup) {
    ringGroup.rotation.z = time / 1000 * 0.025 + scrollProgress * 0.6;
    ringGroup.rotation.y = 0.18 + pointerX * 0.12;
    ringGroup.rotation.x = -0.12 + pointerY * 0.08;
  }
  for (const [index, shard] of shards.entries()) {
    const speed = Number(shard.userData.speed);
    const phase = Number(shard.userData.phase);
    shard.rotation.x += delta * 0.00008 * (1 + index * 0.1);
    shard.rotation.y += delta * 0.00012;
    shard.position.y += Math.sin(time * 0.0004 * speed + phase) * 0.006;
  }
  camera.position.x = pointerX * 2.2;
  camera.position.y = -pointerY * 1.5;
  // Scroll speed pulls the camera in, so a fast scroll reads as a rush.
  camera.position.z = 18 - scrollProgress * 4.5 - scrollSpeed * 2.4;
  camera.lookAt(0, 0, -5);

  postMaterial.uniforms.uTime.value = time / 1000;
  postMaterial.uniforms.uRipple.value = ripple * 0.7;
  postMaterial.uniforms.uScroll.value = scrollProgress;
  postMaterial.uniforms.uSpeed.value = scrollSpeed;
  postMaterial.uniforms.uPointer.value.set(rippleX, rippleY);

  renderer.setRenderTarget(target);
  renderer.render(scene, camera);
  renderer.setRenderTarget(null);
  renderer.render(postScene, postCamera);
}

onMounted(() => {
  void init();
});

onBeforeUnmount(() => {
  disposed = true;
  cancelAnimationFrame(frame);
  unsubscribeStage?.();
  window.removeEventListener("resize", resize);
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("pointermove", onPointer);
  window.removeEventListener("pointerdown", onPointerDown);
  document.removeEventListener("visibilitychange", onVisibility);
  if (scene) disposeObject(scene);
  if (postMaterial) postMaterial.dispose();
  target?.dispose();
  renderer?.dispose();
});
</script>

<template>
  <div class="xp-atmosphere" :class="{ 'xp-atmosphere--fallback': failed }" aria-hidden="true">
    <canvas v-show="!failed" ref="canvas" />
    <div class="xp-atmosphere-glow xp-atmosphere-glow--lilac" />
    <div class="xp-atmosphere-glow xp-atmosphere-glow--mint" />
    <div class="xp-atmosphere-glow xp-atmosphere-glow--peach" />
    <div class="xp-atmosphere-grain" />
    <div class="xp-atmosphere-vignette" />
  </div>
</template>

<style scoped>
/* Without WebGL the canvas contributes nothing, so the wrapper carries the
   paper ground itself and the glow layers become the whole backdrop. */
.xp-atmosphere--fallback {
  background: var(--xp-bg);
}

.xp-atmosphere--fallback .xp-atmosphere-glow {
  opacity: 0.55;
}
</style>