import * as THREE from "three";

const clamp = THREE.MathUtils.clamp;
function smooth(a: number, b: number, v: number) { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
function random(seed: number) { return () => { seed = (Math.imul(seed, 1664525) + 1013904223) | 0; return (seed >>> 0) / 4294967296; }; }
export interface LightPosition { x: number; y: number; visible: boolean; scale: number }
export interface AscentScene {
  resize(): void;
  draw(progress: number, x: number, y: number, time: number, reduced?: boolean): LightPosition[];
  ripple(x: number, y: number, strength?: number): void;
  setPlan(names: string[], details?: string[]): void;
  dispose(): void;
}

/** Original real-time scene: lunar valley → choice beacons → public proposal point cloud.
 *  Palette is warm paper: ink trail on a light ground, terracotta beacons. */
export function createOrbitScene(canvas: HTMLCanvasElement, count: number, names: string[], details: string[] = []): AscentScene {
  const rand = random(219);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));renderer.setClearColor(0xf6f1e8);renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();scene.fog = new THREE.FogExp2(0xf6f1e8, .012);
  const camera = new THREE.PerspectiveCamera(49, 1, .1, 650);
  const target = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: true });
  const resources: { dispose(): void }[] = [target];
  const material = <T extends THREE.Material>(m: T) => { resources.push(m); return m; };
  const geometry = <T extends THREE.BufferGeometry>(g: T) => { resources.push(g); return g; };
  scene.add(new THREE.HemisphereLight(0xfff6e8, 0xd8cbb8, 1.5));
  const sun = new THREE.DirectionalLight(0xfff1dc, 2.6);sun.position.set(-12, 25, -32);scene.add(sun);
  const foreground = new THREE.PointLight(0xffe8cc, 52, 45, 1.5);foreground.position.set(0, 5, 7);scene.add(foreground);
  const hash = (x: number, y: number) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };
  function noise(x: number, y: number) {
    const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
    const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
    return THREE.MathUtils.lerp(THREE.MathUtils.lerp(hash(ix, iy), hash(ix + 1, iy), u), THREE.MathUtils.lerp(hash(ix, iy + 1), hash(ix + 1, iy + 1), u), v);
  }
  function terrainHeight(x: number, z: number) {
    const bank = Math.pow(clamp((Math.abs(x - Math.sin(z * .047) * 4) - 2.8) / 18, 0, 1), 1.35);
    const detail = noise(x * .24, z * .24) * .85 + noise(x * .75, z * .75) * .45 + noise(x * 2.1, z * 2.1) * .15;
    const ridge = 1 - Math.abs(2 * noise(x * .12, z * .12) - 1);
    return bank * (5 + noise(x * .055, z * .055) * 12 + Math.pow(ridge, 3) * 4) + detail * (1 + bank * 2.5) - .5;
  }
  const terrain = geometry(new THREE.PlaneGeometry(140, 190, 225, 280));terrain.rotateX(-Math.PI / 2);terrain.translate(0, 0, -40);
  const positions = terrain.attributes.position, colors = new Float32Array(positions.count * 3);const rockColor = new THREE.Color();
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i), z = positions.getZ(i);positions.setY(i, terrainHeight(x, z));
    const tone = .74 + hash(x * 2, z) * .09;rockColor.setRGB(tone, tone * .96, tone * .9);colors.set([rockColor.r, rockColor.g, rockColor.b], i * 3);
  }
  terrain.setAttribute("color", new THREE.BufferAttribute(colors, 3));terrain.computeVertexNormals();
  const surface = document.createElement("canvas");surface.width = surface.height = 256;const surfaceCtx = surface.getContext("2d")!;
  const pixels = surfaceCtx.createImageData(256, 256);
  for (let i = 0; i < pixels.data.length; i += 4) { const gray = 90 + rand() * 130;pixels.data.set([gray, gray, gray, 255], i); }surfaceCtx.putImageData(pixels, 0, 0);
  const bump = new THREE.CanvasTexture(surface);bump.wrapS = bump.wrapT = THREE.RepeatWrapping;bump.repeat.set(16, 22);resources.push(bump);
  scene.add(new THREE.Mesh(terrain, material(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 0, bumpMap: bump, bumpScale: .08 }))));
  const rocks = new THREE.InstancedMesh(geometry(new THREE.IcosahedronGeometry(1, 0)), material(new THREE.MeshStandardMaterial({ color: 0xcbbba6, roughness: .93 })), 420);
  const dummy = new THREE.Object3D();
  for (let i = 0; i < 420; i++) {
    const x = (rand() - .5) * 90, z = -100 + rand() * 140, r = .035 + rand() ** 5 * 1.15;
    dummy.position.set(x, terrainHeight(x, z) + r * .4, z);dummy.rotation.set(rand() * 6, rand() * 6, rand() * 6);dummy.scale.set(r, r * (.4 + rand()), r * (.5 + rand()));dummy.updateMatrix();rocks.setMatrixAt(i, dummy.matrix);
  }scene.add(rocks);resources.push(rocks);
  // These beacons are the recorded choices, not unrelated decorative stars.
  const nodes = Array.from({ length: Math.max(1, count) }, (_, i) => { const t = i / Math.max(1, count - 1), p = .06 + t * .61;return new THREE.Vector3(Math.sin(i * 2.1) * 2, 2.3 + smooth(0, .79, p) * 60 + 3.2, -12 - t * 13); });
  const dotCanvas = document.createElement("canvas");dotCanvas.width = dotCanvas.height = 128;const dc = dotCanvas.getContext("2d")!;const dg = dc.createRadialGradient(64, 64, 0, 64, 64, 64);
  dg.addColorStop(0, "rgba(255,244,232,1)");dg.addColorStop(.06, "rgba(232,150,108,1)");dg.addColorStop(.22, "rgba(192,92,56,.5)");dg.addColorStop(1, "rgba(192,92,56,0)");dc.fillStyle = dg;dc.fillRect(0, 0, 128, 128);
  const dotTexture = new THREE.CanvasTexture(dotCanvas);resources.push(dotTexture);
  const beacons = nodes.map(point => {
    const m = material(new THREE.SpriteMaterial({ map: dotTexture, color: 0xffffff, transparent: true, blending: THREE.NormalBlending, depthWrite: false }));
    const sprite = new THREE.Sprite(m);sprite.position.copy(point);sprite.scale.setScalar(3.6);scene.add(sprite);
    const light = new THREE.PointLight(0xe3ac72, 65, 22, 1.8);light.position.copy(point);scene.add(light);return { sprite, light };
  });
  const particleCount = window.innerWidth < 650 ? 6500 : 12500;
  const seeds = new Float32Array(particleCount * 4), particlePositions = new Float32Array(particleCount * 3), particleSizes = new Float32Array(particleCount);
  for (let i = 0; i < particleCount; i++) { for (let j = 0; j < 4; j++) seeds[i * 4 + j] = rand();particleSizes[i] = .6 + rand() * 1.4; }
  const dustGeometry = geometry(new THREE.BufferGeometry());dustGeometry.setAttribute("position", new THREE.BufferAttribute(particlePositions, 3));dustGeometry.setAttribute("aSize", new THREE.BufferAttribute(particleSizes, 1));
  const dustMat = material(new THREE.ShaderMaterial({
    uniforms: { uPixelRatio: { value: 1 }, uFormation: { value: 0 }, uOpacity: { value: 1 } },
    vertexShader: `attribute float aSize;uniform float uPixelRatio;void main(){vec4 mv=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*mv;gl_PointSize=clamp(aSize*100.*uPixelRatio/max(4.,-mv.z),.7,5.);}`,
    fragmentShader: `uniform float uFormation;uniform float uOpacity;void main(){float r=length(gl_PointCoord-.5)*2.;if(r>1.)discard;float a=pow(1.-r,1.5)*(.42+uFormation*.34)*uOpacity;gl_FragColor=vec4(mix(vec3(.52,.44,.36),vec3(.20,.16,.13),uFormation),a);}`,
    transparent: true, blending: THREE.NormalBlending, depthWrite: false,
  }));
  const dust = new THREE.Points(dustGeometry, dustMat);dust.frustumCulled = false;scene.add(dust);
  const starPos = new Float32Array(1300 * 3);
  for (let i = 0; i < 1300; i++) starPos.set([(rand() - .5) * 350, 5 + rand() * 220, -65 - rand() * 160], i * 3);
  const starGeo = geometry(new THREE.BufferGeometry());starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));scene.add(new THREE.Points(starGeo, material(new THREE.PointsMaterial({ color: 0xb9a893, size: .11, transparent: true, opacity: .5, depthWrite: false }))));
  const waterMat = material(new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uReveal: { value: 0 } },
    vertexShader: `varying vec3 vWorld;uniform float uTime;void main(){vec3 p=position;p.z+=sin(p.x*.15+uTime*.3)*.15;vec4 w=modelMatrix*vec4(p,1.);vWorld=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
    fragmentShader: `varying vec3 vWorld;uniform float uTime;uniform float uReveal;void main(){vec2 p=vWorld.xz;float h=sin(p.x*.13+sin(p.y*.11+uTime*.13)*1.8)+sin(p.y*.16+cos(p.x*.09)*2.)*.7;float phase=h*10.;float line=pow(.5+.5*cos(phase),28.);float bright=pow(.5+.5*sin(p.x*.19+p.y*.09+uTime*.3),3.);float fade=exp(-length(p-vec2(-7.,-10.))*.018);gl_FragColor=vec4(vec3(.72,.52,.36)*line*(.25+bright*.7),line*fade*uReveal*.42);}`,
    transparent: true, blending: THREE.NormalBlending, depthWrite: false, side: THREE.DoubleSide,
  }));
  const water = new THREE.Mesh(geometry(new THREE.PlaneGeometry(150, 160, 30, 30)), waterMat);water.rotation.x=-Math.PI/2;water.position.set(0,68,-25);scene.add(water);
  // Dense, deterministic glyph coverage: each filled stroke sample gets a particle exactly once.
  // Rendering through the same post-process keeps real ripple refraction on the lettering.
  let planGeometry = new THREE.BufferGeometry();resources.push(planGeometry);
  const planMat = material(new THREE.ShaderMaterial({
    uniforms: { uGather: { value: 0 }, uOpacity: { value: 0 }, uTime: { value: 0 }, uDpr: { value: 1 }, uPanel: { value: new THREE.Vector4(0, 0, 1, 1) }, uViewport: { value: new THREE.Vector2(1, 1) }, uRaster: { value: new THREE.Vector2(1440, 1000) } },
    vertexShader: `attribute vec2 aGlyph;attribute float aCoverage;attribute float aSeed;uniform float uGather;uniform float uTime;uniform float uDpr;uniform vec4 uPanel;uniform vec2 uViewport;uniform vec2 uRaster;varying float vCoverage;
      void main(){vec3 origin=position;origin.x+=sin(aSeed*39.+uTime*.3)*(1.-uGather)*.4;vec4 source=projectionMatrix*modelViewMatrix*vec4(origin,1.);vec2 screen=uPanel.xy+aGlyph*uPanel.zw;vec4 end=vec4(screen.x*2.-1.,1.-screen.y*2.,0.,1.);float settle=smoothstep(aSeed*.10,1.,uGather);gl_Position=mix(source/source.w,end,settle);float spacing=min(uPanel.z*uViewport.x/uRaster.x,uPanel.w*uViewport.y/uRaster.y);gl_PointSize=mix(1.7*uDpr,max(1.,spacing*1.5)*uDpr,settle);vCoverage=aCoverage;}`,
    // A tight edge keeps each sample crisp; the old .65 falloff smeared every
    // dot into its neighbour and made the lettering look out of focus.
    fragmentShader: `uniform float uOpacity;varying float vCoverage;void main(){float r=length(gl_PointCoord-.5)*2.;float a=(1.-smoothstep(.84,1.,r))*vCoverage*uOpacity;if(a<.015)discard;gl_FragColor=vec4(.16,.13,.11,a);}`,
    transparent: true, blending: THREE.NormalBlending, depthTest: false, depthWrite: false,
  }));
  const planPoints = new THREE.Points(planGeometry, planMat);planPoints.frustumCulled=false;planPoints.renderOrder=20;scene.add(planPoints);
  let currentNames = names, currentDetails = details, mobilePlan = window.innerWidth < 650;
  function setPlan(planNames: string[], planDetails: string[] = currentDetails) {
    currentNames = planNames;currentDetails = planDetails;
    const mobile = mobilePlan;
    const c = document.createElement("canvas");c.width = mobile ? 900 : 1440;c.height = mobile ? 1000 : 1000;const t = c.getContext("2d")!;
    t.fillStyle = "#2e2821";t.strokeStyle = "#c9b8a4";
    const labels = planNames.length ? planNames.slice(0, 3) : ["回溯已完成", "保留每次选择", "等待共同决定"];
    t.font = `600 ${mobile ? 56 : 64}px "Microsoft YaHei",sans-serif`;t.fillText(planNames.length ? "最终方案" : "回溯完成", mobile ? 35 : 50, mobile ? 90 : 125);
    t.font = `${mobile ? 27 : 28}px "Segoe UI",sans-serif`;t.fillStyle = "#8b8072";t.fillText("HEYI / OUR COMMON GROUND", mobile ? 35 : 50, mobile ? 140 : 184);
    function wrap(text: string, x: number, y: number, maxWidth: number, lineHeight: number, maxLines: number) {
      let line = "", row = 0;
      for (const char of text) {
        if (t.measureText(line + char).width > maxWidth && line) { t.fillText(line, x, y + row * lineHeight);line = char;row++;if (row >= maxLines) return; }
        else line += char;
      }if (line && row < maxLines) t.fillText(line, x, y + row * lineHeight);
    }
    labels.forEach((name, i) => {
      const x = mobile ? 35 : 50 + i * 450, y = mobile ? 190 + i * 240 : 240, cardWidth = mobile ? 830 : 410, cardHeight = mobile ? 210 : 535;
      t.strokeStyle = "#c9b8a4";t.lineWidth = mobile ? 2 : 2.3;t.strokeRect(x, y, cardWidth, cardHeight);
      t.fillStyle = "#8b8072";t.font = `${mobile ? 27 : 26}px "Microsoft YaHei",sans-serif`;t.fillText(`方案 ${String(i+1).padStart(2,'0')}`, x + 25, y + (mobile ? 41 : 50));
      const cx = mobile ? x+108 : x+205, cy = mobile ? y+120 : y+175, r = mobile ? 45 : 62;
      t.lineWidth = mobile ? 2 : 2.1;t.beginPath();t.arc(cx, cy, r, 0, Math.PI*2);t.stroke();t.beginPath();t.ellipse(cx, cy, r*1.55, r*.48, -.35+i*.35, 0, Math.PI*2);t.stroke();
      t.fillStyle = "#211c17";t.font = `600 ${mobile ? 60 : 62}px "Microsoft YaHei",sans-serif`;
      const labelX = mobile ? x+205 : x+25, labelY = mobile ? y+115 : y+330;
      wrap(name, labelX, labelY, mobile ? 595 : 365, mobile ? 68 : 76, 2);
      t.fillStyle = "#7a6e62";t.font = `${mobile ? 29 : 31}px "Microsoft YaHei",sans-serif`;
      const detail = planDetails[i] || (planNames.length ? "共同方案 · 公开项目" : "个人记录 · 保持私密");
      wrap(detail, mobile ? x+205 : x+25, mobile ? y+172 : y+465, mobile ? 595 : 360, 43, mobile ? 1 : 2);
    });
    t.fillStyle = "#7a6e62";t.font = `${mobile ? 31 : 36}px "Microsoft YaHei",sans-serif`;t.fillText("让每一次选择，都有归处。", mobile ? 35 : 50, mobile ? 965 : 875);
    const data=t.getImageData(0,0,c.width,c.height).data;
    const glyphs:number[]=[], origins:number[]=[], coverage:number[]=[], particleSeeds:number[]=[];
    const rng=random(579), spacing=1.0;
    for(let y=0;y<c.height;y+=spacing) for(let x=0;x<c.width;x+=spacing){
      const offset=(Math.floor(y)*c.width+Math.floor(x))*4, alpha=data[offset+3];if(alpha<24)continue;
      glyphs.push(x/c.width,y/c.height);coverage.push(alpha/255*(.62+data[offset]/255*.38));
      const seed=rng(), angle=rng()*Math.PI*2, h=rng();origins.push(Math.cos(angle)*(.5+rng()*4),5+h*70,-15-h*8+Math.sin(angle)*3);particleSeeds.push(seed);
    }
    const next=new THREE.BufferGeometry();next.setAttribute('position',new THREE.Float32BufferAttribute(origins,3));next.setAttribute('aGlyph',new THREE.Float32BufferAttribute(glyphs,2));next.setAttribute('aCoverage',new THREE.Float32BufferAttribute(coverage,1));next.setAttribute('aSeed',new THREE.Float32BufferAttribute(particleSeeds,1));
    planGeometry.dispose();planGeometry=next;planPoints.geometry=next;
    planMat.uniforms.uRaster.value.set(c.width,c.height);
    canvas.dataset.planParticles=String(coverage.length);canvas.dataset.planRaster=`${c.width}x${c.height}`;
  }setPlan(names,details);
  // Refraction waves are injected by pointer motion, then expand and decay.
  const ripples = Array.from({ length: 18 }, () => new THREE.Vector4(-10, -10, -100, 0));let rippleIndex = 0, timeNow = 0, width = 1, height = 1;
  const postScene = new THREE.Scene(), postCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const postMaterial = material(new THREE.ShaderMaterial({
    uniforms: { uScene: { value: target.texture }, uResolution: { value: new THREE.Vector2(1, 1) }, uTime: { value: 0 }, uRipples: { value: ripples }, uClarity: { value: 0 }, uRippleActive: { value: 0 } },
    vertexShader: "varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}",
    fragmentShader: `precision highp float;varying vec2 vUv;uniform sampler2D uScene;uniform vec2 uResolution;uniform float uTime;uniform vec4 uRipples[18];uniform float uClarity;uniform float uRippleActive;
      void main(){vec2 uv=vUv;vec2 offset=vec2(0.);float foam=0.;float aspect=uResolution.x/uResolution.y;
        // The ripple loop touches every pixel, so it only runs while at least
        // one wave is still alive.
        if(uRippleActive>.5){for(int i=0;i<18;i++){float age=uTime-uRipples[i].z;if(age>=0.&&age<2.){vec2 d=(uv-uRipples[i].xy)*vec2(aspect,1.);float r=length(d);float radius=age*.24;float env=exp(-pow((r-radius)*24.,2.))*exp(-age*1.5)*uRipples[i].w;float wave=sin((r-radius)*125.);offset+=normalize(d+vec2(.0001))*wave*env*.009/vec2(aspect,1.);foam+=pow(max(0.,cos((r-radius)*125.)),12.)*env*.09;}}}
        // Once the proposal has settled the lettering must stay sharp, so the
        // refraction budget drops close to zero instead of merely shrinking.
        float maxOffset=mix(.025,.0006,uClarity);offset=clamp(offset,vec2(-maxOffset),vec2(maxOffset));vec2 at=clamp(uv+offset,.001,.999);vec3 col=texture2D(uScene,at).rgb;vec3 bloom=vec3(0.);
        for(int j=0;j<8;j++){float a=float(j)*.785398;vec2 d=vec2(cos(a),sin(a));vec3 s=texture2D(uScene,at+d*vec2(4.,4.)/uResolution).rgb;vec3 q=texture2D(uScene,at+d*vec2(13.,13.)/uResolution).rgb;bloom+=max(s-.56,0.)*.12+max(q-.64,0.)*.08;}
        // Bloom added highlights for a dark ground; on paper it would blow the
        // frame out, so the ripple only tints and the edges get a light vignette.
        col+=bloom*mix(.25,.05,uClarity)+vec3(.85,.6,.4)*foam*mix(.9,.4,uClarity);col*=1.-.06*length((uv-.5)*vec2(1.,.7));gl_FragColor=vec4(col,1.);}`,
    depthTest: false, depthWrite: false,
  }));postScene.add(new THREE.Mesh(geometry(new THREE.PlaneGeometry(2, 2)), postMaterial));
  const point = new THREE.Vector3();
  function resize() {
    const rect = canvas.getBoundingClientRect();width = Math.max(1, rect.width);height = Math.max(1, rect.height);renderer.setSize(width, height, false);camera.aspect = width / height;camera.updateProjectionMatrix();
    const dpr = renderer.getPixelRatio();target.setSize(Math.round(width * dpr), Math.round(height * dpr));postMaterial.uniforms.uResolution.value.set(width * dpr, height * dpr);dustMat.uniforms.uPixelRatio.value = dpr;
    if(mobilePlan !== (width < 650)){mobilePlan=width<650;setPlan(currentNames,currentDetails);}
    planMat.uniforms.uViewport.value.set(width,height);planMat.uniforms.uDpr.value=dpr;
    // Keep a fixed raster aspect so every glyph retains its intended proportions.
    const region=width<650?{x:.07,y:.16,w:.86,h:.42}:{x:.055,y:.245,w:.55,h:.57};
    const fit=Math.min(region.w*width/planMat.uniforms.uRaster.value.x,region.h*height/planMat.uniforms.uRaster.value.y);
    const panelW=fit*planMat.uniforms.uRaster.value.x/width,panelH=fit*planMat.uniforms.uRaster.value.y/height;
    planMat.uniforms.uPanel.value.set(region.x+(region.w-panelW)/2,region.y+(region.h-panelH)/2,panelW,panelH);
  }
  function draw(progress: number, mouseX: number, mouseY: number, time: number, reduced = false) {
    const p = reduced ? (progress >= .86 ? 1 : .15) : progress;timeNow = time * .001;postMaterial.uniforms.uTime.value = timeNow;
    const ascent = smooth(0, .79, p), formation = smooth(.76, .98, p), cameraY = 2.3 + ascent * 60 + formation * 15.7;
    camera.position.set(mouseX * .55 + Math.sin(p * 4) * 1.2 * (1 - formation), cameraY + mouseY * -.25, 17 + formation * 10);camera.lookAt((width < 650 ? 0 : -formation * 1.8) + mouseX * .18, cameraY + 3.2 * (1 - formation), -16);
    camera.fov = width < 650 ? 65 : 49;camera.updateProjectionMatrix();camera.updateMatrixWorld();
    beacons.forEach(({ sprite, light }, i) => { const emphasis = 1 - Math.min(1, Math.abs(p - i / Math.max(1, nodes.length - 1) * .72) * 4);sprite.material.opacity = (1 - formation) * (.55 + emphasis * .45);sprite.scale.setScalar(3.1 + Math.sin(timeNow * 1.4 + i) * .2 + emphasis * 1.2);light.intensity = 65 * (1 - formation); });
    for (let i = 0; i < particleCount; i++) {
      const s = i * 4, t = seeds[s], angle = seeds[s + 1] * Math.PI * 2 + t * 26 + timeNow * .14, radius = .4 + seeds[s + 2] ** 1.6 * (1.1 + Math.sin(t * 8) ** 2 * 3);
      particlePositions[i * 3] = Math.cos(angle) * radius;particlePositions[i * 3 + 1] = 1.5 + t * 72;particlePositions[i * 3 + 2] = -12 - t * 14 + Math.sin(angle) * radius;
    }
    dustGeometry.attributes.position.needsUpdate = true;dustMat.uniforms.uFormation.value = formation;dustMat.uniforms.uOpacity.value = 1 - smooth(.86, .97, p);waterMat.uniforms.uReveal.value = formation;waterMat.uniforms.uTime.value = timeNow;
    planMat.uniforms.uGather.value=smooth(.73,.965,p);planMat.uniforms.uOpacity.value=smooth(.71,.84,p);planMat.uniforms.uTime.value=timeNow;postMaterial.uniforms.uClarity.value=smooth(.77,.96,p);
    // Skip the per-pixel ripple loop entirely once every wave has decayed.
    let active = 0;for (const wave of ripples) { const age = timeNow - wave.z; if (age >= 0 && age < 2) { active = 1; break; } }
    postMaterial.uniforms.uRippleActive.value = active;
    renderer.setRenderTarget(target);renderer.render(scene, camera);renderer.setRenderTarget(null);renderer.render(postScene, postCamera);
    return nodes.map(node => { point.copy(node).project(camera);return { x: (point.x * .5 + .5) * 100, y: (-point.y * .5 + .5) * 100, visible: point.z < 1 && point.x > -1.1 && point.x < 1.1 && point.y > -.85 && point.y < .75 && p < .88, scale: clamp(22 / camera.position.distanceTo(node), .65, 1.15) }; });
  }
  return { resize, draw, setPlan, ripple(x, y, strength = 1) { ripples[rippleIndex++ % ripples.length].set(x, 1 - y, timeNow, strength); }, dispose() { planGeometry.dispose();resources.forEach(r => r.dispose());renderer.dispose();renderer.forceContextLoss(); } };
}
