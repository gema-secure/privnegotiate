<template>
  <div class="xp-map" aria-hidden="true">
    <svg viewBox="0 0 560 560" fill="none">
      <g class="xp-map-rings">
        <ellipse cx="280" cy="280" rx="212" ry="84" transform="rotate(-28 280 280)" />
        <ellipse cx="280" cy="280" rx="188" ry="68" transform="rotate(34 280 280)" />
        <ellipse cx="280" cy="280" rx="122" ry="196" transform="rotate(8 280 280)" />
        <circle cx="280" cy="280" r="176" />
      </g>
      <g class="xp-map-ticks">
        <path d="M84 280h22M454 280h22M280 84v22M280 454v22" />
        <path d="M142 118l16 16M418 418l16 16M418 142l16-16M142 442l16-16" />
      </g>
      <g class="xp-map-dots">
        <circle cx="102" cy="196" r="3" />
        <circle cx="432" cy="156" r="2.4" class="mint" />
        <circle cx="456" cy="354" r="3" class="peach" />
        <circle cx="156" cy="414" r="2.2" />
        <circle cx="348" cy="92" r="2" class="mint" />
      </g>
      <g class="xp-map-core">
        <circle cx="280" cy="280" r="66" />
        <circle cx="280" cy="280" r="46" class="inner" />
        <text x="280" y="293" text-anchor="middle">和</text>
      </g>
    </svg>
    <span class="xp-map-label l1">预算</span>
    <span class="xp-map-label l2">底线</span>
    <span class="xp-map-label l3">偏好</span>
    <span class="xp-map-label l4">方案</span>
  </div>
</template>

<style scoped>
.xp-map {
  position: relative;
  width: min(530px, 100%);
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  isolation: isolate;
}
.xp-map::before {
  content: "";
  position: absolute;
  inset: 12%;
  border-radius: 50%;
  background: radial-gradient(circle at 42% 38%, rgba(192, 92, 56, 0.2), transparent 42%),
    radial-gradient(circle at 64% 70%, rgba(92, 130, 96, 0.16), transparent 46%),
    radial-gradient(circle at 50% 50%, rgba(227, 172, 114, 0.1), transparent 66%);
  filter: blur(26px);
  animation: map-breathe 7s ease-in-out infinite;
}
svg {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: visible;
}
.xp-map-rings ellipse,
.xp-map-rings circle {
  stroke: rgba(192, 92, 56, 0.25);
  stroke-width: 0.7;
}
.xp-map-rings ellipse:nth-child(2) { stroke: rgba(92, 130, 96, 0.18); }
.xp-map-rings ellipse:nth-child(3) { stroke: rgba(227, 172, 114, 0.16); }
.xp-map-rings { transform-origin: 280px 280px; animation: map-spin 48s linear infinite; }
.xp-map-ticks path { stroke: rgba(59, 51, 43, 0.28); stroke-width: 0.8; }
.xp-map-dots circle {
  fill: #d8c9f0;
  filter: drop-shadow(0 0 8px rgba(192, 92, 56, 0.9));
}
.xp-map-dots .mint { fill: #5c8260; filter: drop-shadow(0 0 8px rgba(92, 130, 96, 0.8)); }
.xp-map-dots .peach { fill: #e3ac72; filter: drop-shadow(0 0 8px rgba(227, 172, 114, 0.8)); }
.xp-map-core > circle:first-child {
  stroke: rgba(59, 51, 43, 0.4);
  fill: rgba(255, 253, 248, 0.64);
  filter: drop-shadow(0 0 36px rgba(192, 92, 56, 0.16));
}
.xp-map-core .inner { stroke: rgba(59, 51, 43, 0.14); }
.xp-map-core text {
  font: 200 42px "Segoe UI", "Microsoft YaHei", sans-serif;
  fill: #efe9f7;
  letter-spacing: 2px;
}
.xp-map-label {
  position: absolute;
  padding: 6px 12px;
  border: 1px solid rgba(74, 60, 46, 0.18);
  border-radius: 999px;
  background: rgba(246, 241, 232, 0.66);
  backdrop-filter: blur(12px);
  color: #9c8fae;
  font: 12px/1 "Segoe UI", "Microsoft YaHei", sans-serif;
  letter-spacing: 2px;
  animation: map-float 7s ease-in-out infinite;
}
.l1 { top: 10%; left: 18%; color: #c05c38; }
.l2 { top: 24%; right: 5%; animation-delay: -1.5s; color: #5c8260; }
.l3 { bottom: 20%; left: 4%; animation-delay: -3.2s; color: #e3ac72; }
.l4 { bottom: 8%; right: 18%; animation-delay: -4.6s; }
@keyframes map-breathe {
  0%, 100% { transform: scale(0.96); opacity: 0.8; }
  50% { transform: scale(1.06); opacity: 1; }
}
@keyframes map-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
@keyframes map-float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-7px); }
}
@media (max-width: 900px) {
  .xp-map { width: min(380px, 78vw); margin: 0 auto; }
  .xp-map-label { font-size: 11px; padding: 5px 10px; }
}
@media (prefers-reduced-motion: reduce) {
  .xp-map::before, .xp-map-rings, .xp-map-label { animation: none; }
}
</style>