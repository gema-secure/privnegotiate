const clamp = (v: number, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const smooth = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a));
  return t * t * (3 - 2 * t);
};

function random(seed: number) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) | 0;
    return (seed >>> 0) / 4294967296;
  };
}

/** Pre-rendered procedural terrain: no remote images, tracking or WebGL requirement. */
function makeMoon() {
  const rand = random(32);
  const size = 768;
  const texture = document.createElement("canvas");
  texture.width = texture.height = size;
  const t = texture.getContext("2d")!;
  t.fillStyle = "#8c8a95";
  t.fillRect(0, 0, size, size);
  for (let i = 0; i < 1300; i++) {
    const x = rand() * size, y = rand() * size, r = 2 + rand() ** 3 * 110;
    const g = t.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, i % 3 ? "rgba(246, 241, 232,.16)" : "rgba(221,214,224,.17)");
    g.addColorStop(1, "rgba(95,91,104,0)");
    t.fillStyle = g;
    t.fillRect(x - r, y - r, r * 2, r * 2);
  }
  for (let i = 0; i < 620; i++) {
    const x = rand() * size, y = rand() * size, r = 1.5 + rand() ** 4 * 37;
    const g = t.createRadialGradient(x - r * .1, y - r * .1, 0, x, y, r);
    g.addColorStop(0, "rgba(232, 224, 212,.40)");
    g.addColorStop(.67, "rgba(201, 184, 164,.30)");
    g.addColorStop(.82, "rgba(215,208,220,.32)");
    g.addColorStop(1, "rgba(143,138,155,0)");
    t.fillStyle = g;
    t.fillRect(x - r, y - r, r * 2, r * 2);
  }
  const source = t.getImageData(0, 0, size, size).data;
  const moon = document.createElement("canvas");
  moon.width = moon.height = size;
  const ctx = moon.getContext("2d")!;
  const image = ctx.createImageData(size, size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const nx = (x / size - .5) * 2, ny = (y / size - .5) * 2;
    const d = nx * nx + ny * ny;
    if (d >= 1) continue;
    const z = Math.sqrt(1 - d);
    const u = .5 + Math.atan2(nx, z) / Math.PI;
    const v = .5 + Math.asin(ny) / Math.PI;
    const from = ((Math.min(size - 1, Math.floor(v * size))) * size + Math.min(size - 1, Math.floor(u * size))) * 4;
    const to = (y * size + x) * 4;
    const light = .14 + Math.max(0, -nx * .47 - ny * .64 + z * .58) * .88;
    const grain = (rand() - .5) * 9;
    image.data[to] = source[from] * light + grain;
    image.data[to + 1] = source[from + 1] * light + grain;
    image.data[to + 2] = source[from + 2] * light + grain + 5;
    image.data[to + 3] = clamp((1 - d) * size / 3) * 255;
  }
  ctx.putImageData(image, 0, 0);
  return moon;
}

function makeGalaxy() {
  const canvas = document.createElement("canvas");
  canvas.width = 1600;
  canvas.height = 1100;
  const ctx = canvas.getContext("2d")!;
  const rand = random(72);
  ctx.translate(800, 550);
  ctx.rotate(-.42);
  ctx.scale(1, .55);
  const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, 650);
  halo.addColorStop(0, "rgba(228,204,255,.32)");
  halo.addColorStop(.18, "rgba(162,121,208,.19)");
  halo.addColorStop(.6, "rgba(89,71,154,.07)");
  halo.addColorStop(1, "rgba(71,54,122,0)");
  ctx.fillStyle = halo;
  ctx.fillRect(-800, -800, 1600, 1600);
  ctx.globalCompositeOperation = "screen";
  for (let i = 0; i < 19000; i++) {
    const r = Math.pow(rand(), .68) * 625;
    const arm = i % 4;
    const angle = arm * Math.PI / 2 + r * .0105 + (rand() - .5) * (.28 + .9 * r / 625);
    const spread = (rand() - .5) * (15 + r * .1);
    const x = Math.cos(angle) * r + spread;
    const y = Math.sin(angle) * r + spread;
    const alpha = (.04 + rand() * .35) * (1 - r / 850);
    ctx.fillStyle = i % 4 === 0 ? `rgba(250,217,191,${alpha})` : `rgba(175,153,236,${alpha})`;
    ctx.beginPath();
    ctx.arc(x, y, .3 + rand() ** 3 * 2.1, 0, Math.PI * 2);
    ctx.fill();
  }
  const core = ctx.createRadialGradient(0, 0, 0, 0, 0, 130);
  core.addColorStop(0, "rgba(255,242,221,.95)");
  core.addColorStop(.12, "rgba(245,219,217,.75)");
  core.addColorStop(.4, "rgba(200,164,212,.22)");
  core.addColorStop(1, "rgba(161,132,190,0)");
  ctx.fillStyle = core;
  ctx.fillRect(-150, -150, 300, 300);
  return canvas;
}

export function createOrbitScene(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return { draw: (_p: number, _x: number, _y: number, _time: number) => {}, resize: () => {} };
  const moon = makeMoon();
  const galaxy = makeGalaxy();
  const rand = random(108);
  const stars = Array.from({ length: 420 }, () => ({ x: rand(), y: rand(), r: .3 + rand() ** 3 * 1.5, z: .2 + rand() * .8, phase: rand() * 7 }));
  let width = 1, height = 1, dpr = 1;
  function resize() {
    const bounds = canvas.getBoundingClientRect();
    width = bounds.width;
    height = bounds.height;
    dpr = Math.min(window.devicePixelRatio || 1, 1.75);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function draw(progress: number, mouseX: number, mouseY: number, time: number) {
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#f6f1e8";
    ctx.fillRect(0, 0, width, height);
    const lift = smooth(0, .87, progress);
    const galaxyIn = smooth(.35, 1, progress);
    const glow = ctx.createRadialGradient(width * .62, height * .63, 0, width * .62, height * .63, width * .7);
    glow.addColorStop(0, `rgba(80,56,109,${.13 + galaxyIn * .16})`);
    glow.addColorStop(.5, "rgba(214, 200, 182,.10)");
    glow.addColorStop(1, "rgba(246, 241, 232, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, width, height);
    for (const star of stars) {
      const x = ((star.x * width + mouseX * 18 * star.z + width) % width);
      const y = ((star.y * height + progress * height * .65 * star.z + mouseY * 13 * star.z) % height + height) % height;
      ctx.fillStyle = `rgba(222,220,246,${(.15 + star.z * .6) * (.82 + .18 * Math.sin(time * .0004 + star.phase))})`;
      ctx.beginPath();
      ctx.arc(x, y, star.r, 0, Math.PI * 2);
      ctx.fill();
      if (star.r > 1.35) {
        ctx.strokeStyle = "rgba(230,216,255,.13)";
        ctx.beginPath();ctx.moveTo(x - 5, y);ctx.lineTo(x + 5, y);ctx.moveTo(x, y - 5);ctx.lineTo(x, y + 5);ctx.stroke();
      }
    }
    if (galaxyIn > 0) {
      const galaxyWidth = Math.min(width * 1.2, height * 1.85) * (.7 + galaxyIn * .38);
      const galaxyHeight = galaxyWidth * 1100 / 1600;
      ctx.save();
      ctx.globalAlpha = galaxyIn * .92;
      ctx.translate(width * .58 + mouseX * 12, height * (.32 + galaxyIn * .18) + mouseY * 10);
      ctx.rotate(-.12 + galaxyIn * .12);
      ctx.drawImage(galaxy, -galaxyWidth / 2, -galaxyHeight / 2, galaxyWidth, galaxyHeight);
      ctx.restore();
    }
    const radius = height * (.94 * Math.pow(1 - lift, 2.6) + .065);
    const moonX = width * (.5 - lift * .2) + mouseX * (18 - lift * 12);
    const moonY = height * (1.56 - lift * .77) + mouseY * (13 - lift * 9);
    const halo = ctx.createRadialGradient(moonX, moonY, radius * .95, moonX, moonY, radius * 1.12);
    halo.addColorStop(0, "rgba(170,143,198,.10)");
    halo.addColorStop(.5, `rgba(177,146,203,${.07 * (1 - lift)})`);
    halo.addColorStop(1, "rgba(100,80,140,0)");
    ctx.fillStyle = halo;
    ctx.fillRect(moonX - radius * 1.13, moonY - radius * 1.13, radius * 2.26, radius * 2.26);
    ctx.drawImage(moon, moonX - radius, moonY - radius, radius * 2, radius * 2);
    const vignette = ctx.createRadialGradient(width * .5, height * .4, height * .1, width * .5, height * .5, width * .8);
    vignette.addColorStop(0, "rgba(246, 241, 232, 0)");
    vignette.addColorStop(1, "rgba(246, 241, 232,.55)");
    ctx.fillStyle = vignette;
    ctx.fillRect(0, 0, width, height);
  }
  return { resize, draw };
}
