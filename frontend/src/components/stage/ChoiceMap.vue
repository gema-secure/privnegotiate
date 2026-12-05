<template>
  <div class="xp-map" aria-hidden="true">
    <svg viewBox="0 0 560 560" fill="none">
      <!-- 外层刻度环：给星轨一个边界，反向缓慢旋转 -->
      <g class="xp-map-orbit">
        <circle cx="280" cy="280" r="244" class="scale" />
        <circle cx="280" cy="280" r="228" class="scale-inner" />
      </g>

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

      <!-- 汇聚连线：每个成员的选择沿虚线流向核心，流向由 stroke-dashoffset 表达 -->
      <g class="xp-map-links">
        <path class="l1" d="M96 196L280 280" />
        <path class="l2" d="M452 216L280 280" />
        <path class="l3" d="M168 428L280 280" />
        <path class="l4" d="M392 396L280 280" />
      </g>

      <!-- 成员节点：编号对应四个人的入口，回答彼此不可见，只在核心汇合 -->
      <g class="xp-map-nodes">
        <g class="node n1"><circle cx="96" cy="196" r="11" /><text x="96" y="200">01</text></g>
        <g class="node n2"><circle cx="452" cy="216" r="11" /><text x="452" y="220">02</text></g>
        <g class="node n3"><circle cx="168" cy="428" r="11" /><text x="168" y="432">03</text></g>
        <g class="node n4"><circle cx="392" cy="396" r="11" /><text x="392" y="400">04</text></g>
      </g>

      <g class="xp-map-dots">
        <circle cx="102" cy="196" r="3" />
        <circle cx="432" cy="156" r="2.4" class="mint" />
        <circle cx="456" cy="354" r="3" class="peach" />
        <circle cx="156" cy="414" r="2.2" />
        <circle cx="348" cy="92" r="2" class="mint" />
        <circle cx="206" cy="128" r="1.6" class="peach" />
        <circle cx="486" cy="268" r="1.8" />
        <circle cx="118" cy="318" r="1.5" class="mint" />
        <circle cx="318" cy="470" r="1.7" />
        <circle cx="238" cy="86" r="1.4" />
        <circle cx="404" cy="462" r="1.5" class="peach" />
      </g>

      <g class="xp-map-core">
        <circle cx="280" cy="280" r="66" class="pulse" />
        <circle cx="280" cy="280" r="66" />
        <circle cx="280" cy="280" r="46" class="inner" />
        <text x="280" y="293">和</text>
      </g>
    </svg>
    <span class="xp-map-label l1"><i>01</i>预算</span>
    <span class="xp-map-label l2"><i>02</i>底线</span>
    <span class="xp-map-label l3"><i>03</i>偏好</span>
    <span class="xp-map-label l4"><i>04</i>方案</span>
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

/* ---------- 外层刻度环 ---------- */
.xp-map-orbit { transform-origin: 280px 280px; animation: map-spin 90s linear infinite reverse; }
.xp-map-orbit .scale {
  stroke: rgba(59, 51, 43, 0.2);
  stroke-width: 0.8;
  stroke-dasharray: 2 12;
}
.xp-map-orbit .scale-inner {
  stroke: rgba(192, 92, 56, 0.22);
  stroke-width: 0.6;
  stroke-dasharray: 26 18;
}

/* ---------- 原有轨道 ---------- */
.xp-map-rings ellipse,
.xp-map-rings circle {
  stroke: rgba(192, 92, 56, 0.25);
  stroke-width: 0.7;
}
.xp-map-rings ellipse:nth-child(2) { stroke: rgba(92, 130, 96, 0.18); }
.xp-map-rings ellipse:nth-child(3) { stroke: rgba(227, 172, 114, 0.16); }
.xp-map-rings { transform-origin: 280px 280px; animation: map-spin 48s linear infinite; }
.xp-map-ticks path { stroke: rgba(59, 51, 43, 0.28); stroke-width: 0.8; }

/* ---------- 汇聚连线 ---------- */
.xp-map-links path {
  stroke-width: 1;
  stroke-linecap: round;
  stroke-dasharray: 3 7;
  animation: map-flow 2.6s linear infinite;
  opacity: 0.75;
}
.xp-map-links .l1 { stroke: rgba(192, 92, 56, 0.62); }
.xp-map-links .l2 { stroke: rgba(92, 130, 96, 0.6); }
.xp-map-links .l3 { stroke: rgba(227, 172, 114, 0.72); }
.xp-map-links .l4 { stroke: rgba(143, 123, 173, 0.6); }
.xp-map-links .l2 { animation-delay: -0.7s; }
.xp-map-links .l3 { animation-delay: -1.4s; }
.xp-map-links .l4 { animation-delay: -2.1s; }

/* ---------- 成员节点 ---------- */
.xp-map-nodes .node circle {
  fill: rgba(255, 253, 248, 0.92);
  stroke-width: 1.2;
  transform-box: fill-box;
  transform-origin: center;
  animation: map-node 4.4s ease-in-out infinite;
}
.xp-map-nodes .node text {
  font: 9px/1 ui-monospace, "Cascadia Mono", Consolas, monospace;
  fill: rgba(59, 51, 43, 0.72);
  text-anchor: middle;
  letter-spacing: 0.4px;
}
.xp-map-nodes .n1 circle { stroke: #c05c38; }
.xp-map-nodes .n2 circle { stroke: #5c8260; animation-delay: -1.1s; }
.xp-map-nodes .n3 circle { stroke: #e3ac72; animation-delay: -2.2s; }
.xp-map-nodes .n4 circle { stroke: #8f7bad; animation-delay: -3.3s; }

/* ---------- 星点 ---------- */
.xp-map-dots circle {
  fill: #d8c9f0;
  filter: drop-shadow(0 0 8px rgba(192, 92, 56, 0.9));
}
.xp-map-dots .mint { fill: #5c8260; filter: drop-shadow(0 0 8px rgba(92, 130, 96, 0.8)); }
.xp-map-dots .peach { fill: #e3ac72; filter: drop-shadow(0 0 8px rgba(227, 172, 114, 0.8)); }

/* ---------- 核心 ---------- */
.xp-map-core > circle:first-child {
  stroke: rgba(59, 51, 43, 0.4);
  fill: rgba(255, 253, 248, 0.64);
  filter: drop-shadow(0 0 36px rgba(192, 92, 56, 0.16));
}
.xp-map-core .inner { stroke: rgba(59, 51, 43, 0.14); }
.xp-map-core .pulse {
  fill: none;
  stroke: rgba(192, 92, 56, 0.5);
  stroke-width: 1.2;
  transform-box: fill-box;
  transform-origin: center;
  animation: map-pulse 3.6s ease-out infinite;
}
.xp-map-core text {
  font: 200 42px "Segoe UI", "Microsoft YaHei", sans-serif;
  fill: #efe9f7;
  letter-spacing: 2px;
}

/* ---------- 标签 ---------- */
.xp-map-label {
  position: absolute;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border: 1px solid rgba(74, 60, 46, 0.18);
  border-radius: 999px;
  background: rgba(246, 241, 232, 0.66);
  backdrop-filter: blur(12px);
  color: #9c8fae;
  font: 13px/1 "Segoe UI", "Microsoft YaHei", sans-serif;
  letter-spacing: 2px;
  animation: map-float 7s ease-in-out infinite;
}
.xp-map-label i {
  font: 10px/1 ui-monospace, "Cascadia Mono", Consolas, monospace;
  font-style: normal;
  letter-spacing: 0;
  opacity: 0.62;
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
@keyframes map-flow {
  from { stroke-dashoffset: 20; }
  to { stroke-dashoffset: 0; }
}
@keyframes map-node {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.18); }
}
@keyframes map-pulse {
  0% { transform: scale(1); opacity: 0.7; }
  100% { transform: scale(1.62); opacity: 0; }
}

@media (max-width: 900px) {
  .xp-map { width: min(380px, 78vw); margin: 0 auto; }
  .xp-map-label { font-size: 12px; padding: 5px 10px; }
}
@media (prefers-reduced-motion: reduce) {
  .xp-map::before,
  .xp-map-rings,
  .xp-map-orbit,
  .xp-map-label,
  .xp-map-links path,
  .xp-map-nodes .node circle,
  .xp-map-core .pulse { animation: none; }
  .xp-map-core .pulse { opacity: 0.35; }
}
</style>
