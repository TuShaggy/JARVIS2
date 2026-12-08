/* Cerebro 3D con Three.js r128 local (hud/lib). Portado de docs/diseno/demo-v2.html.
   Habla con el HUD solo por atributos de #cerebro (data-modo, data-chispa, data-tarjeta) y por los <li> de #agentes, sin API entre los dos.
   Si no hay THREE, WebGL falla o se pierde el contexto, no se pone data-3d y se ve el SVG plano de index.html. */
(() => {
  const $ = (id) => document.getElementById(id);
  const caja = $("cerebro"), canvas = $("cerebro3d"), medio = $("medio");
  if (!caja || !canvas || !window.THREE || !THREE.UnrealBloomPass) return;
  const reducir = matchMedia("(prefers-reduced-motion: reduce)");

  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" }); }
  catch (e) { console.warn("Cerebro 3D: sin WebGL, se queda el SVG", e); return; }

  // --- números a afinar (cada uno se baja solo si el gasto lo pide: ver DECISIONES.md) ---
  const N = 9000, D = 2600, FPS_MAX = 75, DESPLAZA = -0.75;
  let semilla = 7; const rnd = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
  const R = Math.random;
  renderer.setClearColor(0x02050a, 1);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
  camera.position.set(0, 0, 5.3);
  const world = new THREE.Group(); scene.add(world);
  const brain = new THREE.Group(); world.add(brain);
  world.position.y = 0.28;
  let size = 1;
  const U = { uTime: { value: 0 }, uPhase: { value: 0 }, uTalk: { value: 0 }, uScale: { value: 1 }, uPx: { value: 1 }, uSpark: { value: 0 }, uDensity: { value: 0.15 }, uGlow: { value: 1 }, uCam: { value: 5.3 } };

  // Partículas: corteza y nube interior
  const pos = new Float32Array(N * 3), rnda = new Float32Array(N), shell = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const isShell = i < N * 0.68;
    const u = rnd() * 2 - 1, th = rnd() * Math.PI * 2, s = Math.sqrt(1 - u * u);
    const r = isShell ? 1 + (rnd() - 0.5) * 0.09 : Math.pow(rnd(), 1.8) * 0.82;
    pos[i * 3] = s * Math.cos(th) * r; pos[i * 3 + 1] = u * r; pos[i * 3 + 2] = s * Math.sin(th) * r;
    rnda[i] = rnd(); shell[i] = isShell ? 1 : 0;
  }
  const pg = new THREE.BufferGeometry();
  pg.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  pg.setAttribute("aRand", new THREE.BufferAttribute(rnda, 1));
  pg.setAttribute("aShell", new THREE.BufferAttribute(shell, 1));
  brain.add(new THREE.Points(pg, new THREE.ShaderMaterial({
    uniforms: U, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute float aRand; attribute float aShell; uniform float uTime,uPhase,uTalk,uScale,uPx,uGlow,uCam; varying float vA; varying float vHeat;
    void main(){ vec3 p=position; float r=length(p);
      float a=uPhase*0.9*(1.0-r); float c=cos(a), s=sin(a); p.xz=mat2(c,-s,s,c)*p.xz;
      float n=sin(dot(position,vec3(3.1,2.3,4.7))*1.6+uPhase*2.2+aRand*6.28);
      p*=1.0+0.04*n+uTalk*0.11*sin(r*13.0-uTime*8.0+aRand*2.0);
      p*=uScale; vec4 mv=modelViewMatrix*vec4(p,1.0); gl_Position=projectionMatrix*mv;
      float depth=clamp((-mv.z-(uCam-1.1))/2.2,0.0,1.0);
      gl_PointSize=uPx*(1.1+2.4*aRand*aRand)*(1.5-depth)*(uCam/-mv.z);
      vA=mix(1.0,0.14,depth)*mix(0.42,0.7,aShell)*uGlow; vHeat=1.0-smoothstep(0.0,0.55,r); }`,
    fragmentShader: `varying float vA; varying float vHeat;
    void main(){ float d=length(gl_PointCoord-0.5); float a=smoothstep(0.5,0.0,d);
      vec3 col=mix(vec3(0.06,0.42,0.62),vec3(0.55,0.95,1.0),a); col=mix(col,vec3(0.36,0.42,1.0),(1.0-vHeat)*0.22); col=mix(col,vec3(1.0),vHeat*0.28);
      gl_FragColor=vec4(col,a*vA); }`
  })));

  // Filamentos hacia el centro con chispas
  const M = 240, nodes = [];
  for (let i = 0; i < M; i++) {
    const y = 1 - 2 * (i + 0.5) / M, rr = Math.sqrt(1 - y * y), t = i * Math.PI * (3 - Math.sqrt(5)), j = 1.02 + (rnd() - 0.5) * 0.05;
    nodes.push(new THREE.Vector3(rr * Math.cos(t) * j, y * j, rr * Math.sin(t) * j));
  }
  const lp = [], lt = [], lph = [];
  for (let i = 0; i < 90; i++) { const a = nodes[Math.floor(rnd() * M)], ph = rnd(); lp.push(a.x, a.y, a.z, a.x * 0.12, a.y * 0.12, a.z * 0.12); lt.push(0, 1); lph.push(ph, ph); }
  const lg = new THREE.BufferGeometry();
  lg.setAttribute("position", new THREE.Float32BufferAttribute(lp, 3));
  lg.setAttribute("aT", new THREE.Float32BufferAttribute(lt, 1));
  lg.setAttribute("aPh", new THREE.Float32BufferAttribute(lph, 1));
  brain.add(new THREE.LineSegments(lg, new THREE.ShaderMaterial({
    uniforms: U, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute float aT; attribute float aPh; uniform float uScale,uCam; varying float vT; varying float vPh; varying float vD;
    void main(){ vT=aT; vPh=aPh; vec4 mv=modelViewMatrix*vec4(position*uScale,1.0); vD=clamp((-mv.z-(uCam-1.1))/2.2,0.0,1.0); gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `uniform float uSpark,uDensity,uGlow; varying float vT; varying float vPh; varying float vD;
    void main(){ float cyc=uSpark+vPh; float on=step(fract(sin(floor(cyc)*12.9898+vPh*78.233)*43758.5453),uDensity);
      float x=fract(cyc)*1.25-vT; float sp=on*smoothstep(0.22,0.0,x)*step(0.0,x);
      float base=mix(0.16,0.035,vD); vec3 col=mix(vec3(0.3,0.85,0.95),vec3(0.95,1.0,1.0),sp);
      gl_FragColor=vec4(col,(base+sp*1.4*(1.0-vD*0.7))*uGlow); }`
  })));

  // Núcleo y halo
  const glowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d"); const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(0.18, "rgba(160,245,250,.85)"); gr.addColorStop(0.5, "rgba(60,170,200,.18)"); gr.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
  const sprite = (o) => new THREE.Sprite(new THREE.SpriteMaterial(Object.assign({ map: glowTex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }, o)));
  const core = sprite({ opacity: 0.5 }); core.scale.set(0.75, 0.75, 1); world.add(core);
  const halo = sprite({ color: 0x2a62d8, opacity: 0.42 }); halo.scale.set(5.2, 5.2, 1); halo.position.z = -1.2; world.add(halo);

  // Estrellas que viajan hacia ti
  const dp = new Float32Array(D * 3), dsp = new Float32Array(D);
  const starAt = (i, z) => { let x, y; do { x = (R() * 2 - 1) * 11; y = (R() * 2 - 1) * 7; } while (x * x + y * y < 2.2); dp[i * 3] = x; dp[i * 3 + 1] = y; dp[i * 3 + 2] = z; };
  for (let i = 0; i < D; i++) { starAt(i, -22 + R() * 25); dsp[i] = 0.25 + R() * R() * 1.4; }
  const dg = new THREE.BufferGeometry(); dg.setAttribute("position", new THREE.BufferAttribute(dp, 3));
  scene.add(new THREE.Points(dg, new THREE.PointsMaterial({ map: glowTex, color: 0x9cc6dd, size: 0.075, transparent: true, opacity: 0.75, depthWrite: false, blending: THREE.AdditiveBlending })));

  // Brillo (bloom). Todo en HalfFloat: en 8 bits los degradados oscuros salen a bandas (resize() pone el tamaño)
  const composer = new THREE.EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType }));
  composer.addPass(new THREE.RenderPass(scene, camera));
  const bloom = new THREE.UnrealBloomPass(new THREE.Vector2(256, 256), 1.0, 0.62, 0.0);
  // UnrealBloomPass crea sus búferes en 8 bits; se cambian antes del primer dibujo, sin tocar hud/lib
  for (const rt of [bloom.renderTargetBright, ...bloom.renderTargetsHorizontal, ...bloom.renderTargetsVertical]) rt.texture.type = THREE.HalfFloatType;
  // en 8 bits el alfa del brillo (~2) se recortaba a 1; en HalfFloat no, y el brillo se sumaría doble
  bloom.materialCopy.fragmentShader = bloom.materialCopy.fragmentShader.replace("opacity * texel", "min( opacity * texel, 1.0 )");
  composer.addPass(bloom);
  // Pase final: la viñeta (la misma de .vineta en index.html) y un ruido fijo de ±1/255 al pasar a 8 bits
  composer.addPass(new THREE.ShaderPass({
    uniforms: { tDiffuse: { value: null } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
    float azar(vec2 p){ vec3 q=fract(p.xyx*0.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
    void main(){ vec3 col=min(texture2D(tDiffuse,vUv).rgb,1.0);
      float d=length((vUv-vec2(0.5,0.55))/vec2(0.7071,0.7778));
      col*=1.0-0.55*clamp((d-0.35)/0.65,0.0,1.0);
      col+=(azar(gl_FragCoord.xy)+azar(gl_FragCoord.xy+59.0)-1.0)/255.0;
      gl_FragColor=vec4(col,1.0); }`
  }));

  const resize = () => {
    const w = innerWidth, h = innerHeight, dpr = Math.min(devicePixelRatio || 1, 2);
    renderer.setPixelRatio(dpr); renderer.setSize(w, h, false); composer.setPixelRatio(dpr); composer.setSize(w, h);
    camera.aspect = w / h; camera.position.z = w < 760 ? 7 : 5.3; U.uCam.value = camera.position.z; camera.updateProjectionMatrix();
    U.uPx.value = dpr * Math.min(1.25, Math.max(0.7, h / 900));
    if (reducir.matches) quieto();
  };

  // Los 4 estados; el HUD pone data-modo en #cerebro
  const STATES = {
    reposo: { speed: 0.18, spark: 0.14, density: 0.16, bloom: 0.7, scale: 1, talk: 0, core: 0.34 },
    pensando: { speed: 0.85, spark: 0.62, density: 0.62, bloom: 1.05, scale: 0.93, talk: 0, core: 0.44 },
    trabajando: { speed: 0.5, spark: 0.48, density: 0.5, bloom: 0.9, scale: 0.94, talk: 0, core: 0.4 },
    hablando: { speed: 0.35, spark: 0.3, density: 0.35, bloom: 0.9, scale: 1.02, talk: 1, core: 0.4 }
  };
  const cur = Object.assign({}, STATES.reposo);
  const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
  addEventListener("pointermove", (e) => { mouse.tx = e.clientX / innerWidth - 0.5; mouse.ty = e.clientY / innerHeight - 0.5; });
  let chispaVista = caja.dataset.chispa, pulso = 0;
  const v = new THREE.Vector3(), va = new THREE.Vector3(), vb = new THREE.Vector3();

  // Agentes: una bolita de partículas por cada <li> de #agentes, unida a la esfera por una fibra con una chispa que viaja
  const lista = $("agentes"), agentes = new Map();  // li -> sus piezas 3D
  const SALIDAS = [[[-1, 0.6, 0.3], 0.75], [[0.5, 1, 0.45], 0.42], [[-1, -0.25, 0.3], 0.55], [[0.4, -1, 0.4], 0.6], [[1, 0.3, 0.5], 0.5]];
  let brotados = 0;
  const brota = (li) => {
    const [dir, alcance] = SALIDAS[brotados++ % SALIDAS.length];
    const g = new THREE.Group(), n = 260, bp = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { const u = R() * 2 - 1, th = R() * 6.283, s2 = Math.sqrt(1 - u * u), r = 0.13 * Math.cbrt(R()); bp[i * 3] = s2 * Math.cos(th) * r; bp[i * 3 + 1] = u * r; bp[i * 3 + 2] = s2 * Math.sin(th) * r; }
    const bg = new THREE.BufferGeometry(); bg.setAttribute("position", new THREE.BufferAttribute(bp, 3));
    const bola = new THREE.Points(bg, new THREE.PointsMaterial({ map: glowTex, size: 0.045, color: 0xa8f4ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    const brillo = sprite({ color: 0x7fe7ee, opacity: 0 }); brillo.scale.set(0.5, 0.5, 1);
    const fibra = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]),
      new THREE.LineBasicMaterial({ color: 0x7fe7ee, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    const chispa = sprite({ color: 0xffffff, opacity: 0 }); chispa.scale.set(0.09, 0.09, 1);
    fibra.frustumCulled = false;  // sus puntos cambian cada fotograma: su esfera de recorte se quedaría en el origen
    g.add(bola, brillo); world.add(g, fibra, chispa);
    return { li, dir: new THREE.Vector3(...dir).normalize(), alcance, g, bola, brillo, fibra, chispa, p: 0, semilla: R() * 6.28 };
  };
  const pasoAgentes = (dt, t, snap) => {
    if (lista) for (const li of lista.children) if (!agentes.has(li)) agentes.set(li, brota(li));
    for (const [li, a] of agentes) {
      const fuera = !li.isConnected || li.hasAttribute("data-sale"), on = fuera ? 0 : 1;
      a.p = snap ? on : a.p + (on - a.p) * (1 - Math.exp(-dt / (on ? 0.55 : 0.4)));
      if (fuera && a.p < 0.01) {  // ya ha vuelto a la esfera
        world.remove(a.g, a.fibra, a.chispa);
        a.bola.geometry.dispose(); a.fibra.geometry.dispose();  // la geometría de los Sprite es compartida: no se libera
        for (const o of [a.bola, a.brillo, a.fibra, a.chispa]) o.material.dispose();
        agentes.delete(li);
        continue;
      }
      const e = a.p, sc = cur.scale * size;
      a.g.position.copy(a.dir).multiplyScalar((1 + a.alcance * e) * sc); a.g.position.y += Math.sin(t * 0.9 + a.semilla) * 0.04 * e;
      a.g.scale.setScalar((0.2 + 0.8 * e) * size); a.g.rotation.y += dt * 0.6;
      a.bola.material.opacity = 0.85 * e; a.brillo.material.opacity = 0.35 * e;
      va.copy(a.dir).multiplyScalar(0.98 * sc); vb.copy(a.g.position);
      const fp = a.fibra.geometry.attributes.position; fp.setXYZ(0, va.x, va.y, va.z); fp.setXYZ(1, vb.x, vb.y, vb.z); fp.needsUpdate = true;
      a.fibra.material.opacity = 0.35 * e;
      const f = (t * 0.7 + a.semilla) % 1; a.chispa.position.lerpVectors(va, vb, f); a.chispa.material.opacity = e * Math.sin(f * Math.PI);
    }
  };

  const step = (dt, snap) => {
    const target = STATES[caja.dataset.modo] || STATES.reposo;
    if (caja.dataset.chispa !== chispaVista) { chispaVista = caja.dataset.chispa; pulso = 0.6; }
    pulso = Math.max(0, pulso - dt);
    const k = snap ? 1 : 1 - Math.exp(-dt / 0.7);
    for (const key in cur) cur[key] += (target[key] - cur[key]) * k;
    const t = performance.now() / 1000;
    U.uTime.value = t; U.uPhase.value += dt * cur.speed; U.uSpark.value += dt * (cur.spark + (pulso ? 2 : 0));
    U.uDensity.value = pulso ? Math.max(cur.density, 0.7) : cur.density;
    const wave = target === STATES.hablando ? (0.55 + 0.45 * Math.sin(t * 7.1) * Math.sin(t * 2.3 + 1)) : 0;
    U.uTalk.value = cur.talk * Math.abs(wave);
    U.uScale.value = cur.scale * size * (1 + 0.012 * Math.sin(t * Math.PI / 2));
    bloom.strength = cur.bloom;
    brain.rotation.y += dt * cur.speed * 0.55;
    mouse.x += (mouse.tx - mouse.x) * k; mouse.y += (mouse.ty - mouse.y) * k;
    world.rotation.x = 0.18 + mouse.y * 0.35; world.rotation.y = mouse.x * 0.5;
    const b = cur.core * (1 + 0.08 * Math.sin(t * Math.PI / 2)); core.scale.set(b * size, b * size, 1);
    if (!snap) { const sp = 0.55 + cur.speed * 1.6; for (let i = 0; i < D; i++) { const z = dp[i * 3 + 2] + dt * dsp[i] * sp; if (z > 4.6) starAt(i, -22); else dp[i * 3 + 2] = z; } dg.attributes.position.needsUpdate = true; }
    const kk = snap ? 1 : 1 - Math.exp(-dt / 0.6), hay = caja.hasAttribute("data-tarjeta");
    world.position.x += ((hay ? DESPLAZA : 0) - world.position.x) * kk; size += ((hay ? 0.8 : 1) - size) * kk;
    halo.scale.setScalar(5.2 * size); halo.material.opacity = 0.11 + 0.04 * Math.sin(t * Math.PI / 2) + cur.bloom * 0.05;
    pasoAgentes(dt, t, snap);
    return target === STATES.reposo && !pulso && Math.abs(cur.speed - STATES.reposo.speed) < 0.02;
  };
  const dibuja = () => {
    composer.render();
    if (medio) { v.set(world.position.x, 0, 0).project(camera); medio.style.transform = `translateX(${(v.x * innerWidth / 2).toFixed(1)}px)`; }
    for (const a of agentes.values()) {  // la etiqueta, debajo de su bolita
      a.g.getWorldPosition(v); v.project(camera);
      a.li.style.transform = `translate(${((v.x + 1) / 2 * innerWidth).toFixed(1)}px, ${((1 - v.y) / 2 * innerHeight + 34).toFixed(1)}px) translate(-50%, 0)`;
      a.li.style.opacity = Math.max(0, a.p * 1.4 - 0.4).toFixed(2);
    }
  };
  // Reducir movimiento: un fotograma fijo, que se repinta al cambiar de estado o de tamaño
  const quieto = () => { U.uPhase.value = 0.6; U.uSpark.value = 0.4; step(0.016, true); dibuja(); };

  // Tope de fps: el divisor exacto del refresco de la pantalla que no pasa de FPS_MAX (280 Hz → 70, 144 → 72, 60 → 60).
  // El refresco es el cuartil bajo de los intervalos, que no se infla si algún fotograma tarda. El +1 perdona el redondeo del reloj.
  const refresco = (ms) => [...ms].sort((a, b) => a - b)[ms.length >> 2];
  const cadaCuantos = (periodo) => Math.max(1, Math.ceil(1000 / periodo / (FPS_MAX + 1)));
  let raf = 0, ultimo = 0, anterior = 0, espera = 0, oculta = document.hidden;
  const intervalos = [];
  const loop = (ahora) => {
    raf = requestAnimationFrame(loop);
    // se mide siempre: si la ventana cambia de monitor, `espera` se recalcula en menos de 2 s
    if (ahora > anterior) intervalos.push(ahora - anterior);
    anterior = ahora;
    if (intervalos.length >= 60) { const periodo = refresco(intervalos); espera = (cadaCuantos(periodo) - 0.5) * periodo; intervalos.length = 0; }
    // por tiempo y no contando refrescos: si un fotograma tarda y se pierde un refresco, el siguiente ya pinta
    if (ahora - ultimo < espera) return;  // no se actualiza `ultimo`: el dt siguiente suma los fotogramas saltados
    const dt = (ahora - ultimo) / 1000;
    ultimo = ahora; step(Math.min(dt, 0.1)); dibuja();
  };
  const arranca = () => {
    cancelAnimationFrame(raf); raf = 0;
    if (renderer.getContext().isContextLost() || oculta) return;
    if (reducir.matches) return quieto();
    ultimo = anterior = performance.now(); intervalos.length = 0; raf = requestAnimationFrame(loop);
  };

  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); cancelAnimationFrame(raf); raf = 0; caja.removeAttribute("data-3d"); });
  document.addEventListener("visibilitychange", () => { oculta = document.hidden; arranca(); });
  reducir.addEventListener("change", arranca);
  new MutationObserver(() => { if (reducir.matches) quieto(); }).observe(caja, { attributes: true });
  if (lista) new MutationObserver(() => { if (reducir.matches) quieto(); }).observe(lista, { childList: true, attributes: true, subtree: true });
  addEventListener("resize", resize);
  caja.setAttribute("data-3d", ""); resize(); arranca();
})();
