/* Cerebro 3D en WebGL a mano, sin librerías. Geometría fija en búferes; cada fotograma solo cambia uniforms.
   Si WebGL falla o se pierde, se quita data-3d y se ve el SVG plano de index.html. */
(() => {
  const caja = document.getElementById("cerebro"), canvas = document.getElementById("cerebro3d");
  const gl = canvas && canvas.getContext("webgl", { antialias: true, alpha: true, premultipliedAlpha: true });
  if (!gl) return;

  // --- números a afinar ---
  const N_ESFERA = 300, N_NUBE = 120, N_LARGAS = 40, K_VECINOS = 3;
  const ESCALA = 0.67, CAMARA = 3.2, TAN = 0.3153;            // esfera de 215/640 del lienzo, FOV 35°
  const GIRO = [6, 24], CHISPA = [1 / 8, 1 / 1.8], PUERTA = [0.09, 0.42];  // [calm, busy]: °/s, ciclos/s, fracción de líneas con chispa
  const NIVELES = [0.06, 0.14, 0.28, 0.32], PESOS = [0.3, 0.3, 0.25, 0.15];  // alfa de las líneas, como el SVG
  const ALFA_NUBE = 0.35, LINEAS = 2, TAU_K = 0.8, FPS_CALM = 33;         // FPS_CALM > 0 limita el reposo (ms entre fotogramas)

  // --- geometría con semilla fija: el cerebro es siempre el mismo ---
  let semilla = 7;
  const rnd = () => { semilla |= 0; semilla = semilla + 0x6D2B79F5 | 0; let t = Math.imul(semilla ^ semilla >>> 15, 1 | semilla);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const pts = [];
  for (let i = 0; i < N_ESFERA; i++) {
    const y = 1 - 2 * (i + 0.5) / N_ESFERA, r = Math.sqrt(1 - y * y), a = i * 2.399963, f = 1 + (rnd() - 0.5) * 0.08;
    pts.push({ p: [Math.cos(a) * r * f, y * f, Math.sin(a) * r * f], s: 6 + rnd() * 4, b: 0.75 + rnd() * 0.25, esfera: 1 });
  }
  for (let i = 0; i < N_NUBE; i++) {
    const y = 2 * rnd() - 1, r = Math.sqrt(1 - y * y), a = rnd() * 6.2832, d = 0.18 + 0.42 * rnd() * rnd();  // más densa hacia el centro
    pts.push({ p: [Math.cos(a) * r * d, y * d, Math.sin(a) * r * d], s: 4 + rnd() * 3, b: ALFA_NUBE * (0.6 + rnd() * 0.4), esfera: 0 });
  }
  const dist = (a, b) => Math.hypot(a.p[0] - b.p[0], a.p[1] - b.p[1], a.p[2] - b.p[2]);
  const vistas = new Set(), lineas = [];
  const unir = (i, j) => {
    const k = i < j ? i + "-" + j : j + "-" + i;
    if (i === j || vistas.has(k)) return;
    vistas.add(k);
    let n = rnd(), c = 0; while (n > PESOS[c] && c < 3) n -= PESOS[c++];
    lineas.push({ a: i, b: j, alfa: NIVELES[c], fase: rnd(), rango: rnd() });
  };
  pts.forEach((p, i) => pts.map((q, j) => [dist(p, q), j]).sort((x, y) => x[0] - y[0]).slice(1, 1 + K_VECINOS).forEach(([, j]) => unir(i, j)));
  for (let n = 0; n < N_LARGAS; n++) unir(Math.floor(rnd() * N_ESFERA), N_ESFERA + Math.floor(rnd() * N_NUBE));
  // cada neurona se enciende cuando llega la chispa de una de sus conexiones
  lineas.forEach(l => { const q = pts[l.b]; if (q.fase === undefined) { q.fase = l.fase; q.rango = l.rango; } });
  pts.forEach(p => { if (p.fase === undefined) { p.fase = 0; p.rango = 2; } });
  console.assert(pts.length === N_ESFERA + N_NUBE, "neuronas", pts.length);
  console.assert(lineas.length === vistas.size && lineas.length > N_ESFERA, "líneas duplicadas o escasas", lineas.length);

  // --- programas ---
  const COMUN = `precision mediump float;
    uniform mat3 uM; uniform float uPh, uGate, uPx, uD, uLa;
    vec3 giro(vec3 p) { return uM * p * ${ESCALA}; }
    vec4 proyecta(vec3 q) { return vec4(q.xy / ((${CAMARA} - q.z) * ${TAN}), 0.0, 1.0); }
    float prof(vec3 q) { return clamp((q.z / ${ESCALA} + 1.0) * 0.5, 0.0, 1.0); }
    float luz(float t) { return mix(0.18, 1.0, pow(t, 1.5)); }`;
  const compila = (vs, fs) => {
    const pr = gl.createProgram();
    [[gl.VERTEX_SHADER, COMUN + vs], [gl.FRAGMENT_SHADER, "precision mediump float;" + fs]].forEach(([tipo, src]) => {
      const s = gl.createShader(tipo); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(pr, s);
    });
    gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
    return pr;
  };
  const CIAN = "vec3(0.498, 0.906, 0.933)", CHISPA_C = "vec3(0.91, 0.984, 0.992)", FRENTE = "vec3(0.863, 0.914, 0.949)";
  let progP, progL;
  try {
    progL = compila(`attribute vec3 aP; attribute float aE, aAl, aF, aR; varying float vL, vE, vP, vOn, vS;
      void main() { vec3 q = giro(aP); gl_Position = proyecta(q); float t = prof(q);
        vL = luz(t) * aAl * uLa; vS = mix(0.45, 1.0, t); vE = aE; vP = fract(uPh + aF); vOn = step(aR, uGate); }`,
      `varying float vL, vE, vP, vOn, vS;
      void main() { float w = (vE - (vP / 0.18 * 1.18 - 0.18)) / 0.18;
        float s = vOn * step(vP, 0.18) * step(0.0, w) * step(w, 1.0) * w * w;
        float a = vL + s * vS; gl_FragColor = vec4(${CIAN} * vL + ${CHISPA_C} * s * vS, a); }`);
    progP = compila(`attribute vec3 aP; attribute float aS, aB, aF, aR; varying float vB, vT, vA;
      void main() { vec3 q = giro(aP); gl_Position = proyecta(q); float t = prof(q);
        float p = fract(uPh + aF);  // llegada de la chispa: la neurona se enciende un instante
        vA = step(aR, uGate) * smoothstep(0.18, 0.19, p) * (1.0 - smoothstep(0.21, 0.23, p));
        vB = luz(t) * aB * (1.0 + vA * 1.2); vT = t;
        gl_PointSize = max(aS * mix(0.6, 1.25, t) * (1.0 + vA * 0.4) * uPx * uD, 2.0 * uD); }`,
      `varying float vB, vT, vA;
      void main() { float d = length(gl_PointCoord - 0.5) * 2.0; if (d > 1.0) discard;
        float a = pow(1.0 - smoothstep(0.0, 1.0, d), 0.7) * vB;
        vec3 c = mix(mix(${CIAN}, ${FRENTE}, 0.25 * vT), ${CHISPA_C}, vA * 0.7);
        gl_FragColor = vec4(c * a, a); }`);
  } catch (e) { console.warn("Cerebro 3D: sin WebGL, se queda el SVG", e); return; }

  const buffer = (datos, pr, attrs) => {
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(datos), gl.STATIC_DRAW);
    const paso = attrs.reduce((s, [, n]) => s + n, 0) * 4; let o = 0;
    return () => { gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      attrs.forEach(([nombre, n]) => { const loc = gl.getAttribLocation(pr, nombre);
        gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, paso, o); o += n * 4; }); o = 0; };
  };
  const enlazaP = buffer(pts.flatMap(p => [...p.p, p.s, p.b, p.fase, p.rango]), progP, [["aP", 3], ["aS", 1], ["aB", 1], ["aF", 1], ["aR", 1]]);
  const enlazaL = buffer(lineas.flatMap(l => [0, 1].flatMap(e => [...pts[e ? l.b : l.a].p, e, l.alfa, l.fase, l.rango])), progL,
    [["aP", 3], ["aE", 1], ["aAl", 1], ["aF", 1], ["aR", 1]]);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.clearColor(0, 0, 0, 0);

  // --- estado y dibujo ---
  let lado = 0, dpr = 1, k = 0, ang = 0, fase = 0, reloj = 0, ultimo = 0, raf = 0;
  const reducir = matchMedia("(prefers-reduced-motion: reduce)");
  const unif = (pr, n) => gl.getUniformLocation(pr, n);

  function dibuja() {
    const tilt = (18 + 4 * Math.sin(reloj * 6.2832 / 16)) * Math.PI / 180, cy = Math.cos(ang), sy = Math.sin(ang), cx = Math.cos(tilt), sx = Math.sin(tilt);
    // Rx(tilt) · Ry(ang), por columnas
    const M = [cy, sx * sy, -cx * sy, 0, cx, sx, sy, -sx * cy, cx * cy];
    const px = Math.min(1, Math.max(0.57, lado / 560)), chico = (1 - px) / 0.43;  // a 320 px: puntos ×0,57 y líneas ×1,3
    gl.viewport(0, 0, canvas.width, canvas.height); gl.clear(gl.COLOR_BUFFER_BIT);
    [[progL, enlazaL, gl.LINES, lineas.length * 2], [progP, enlazaP, gl.POINTS, pts.length]].forEach(([pr, enlaza, modo, n]) => {
      gl.useProgram(pr); enlaza();
      gl.uniformMatrix3fv(unif(pr, "uM"), false, M);
      gl.uniform1f(unif(pr, "uPh"), fase); gl.uniform1f(unif(pr, "uGate"), PUERTA[0] + (PUERTA[1] - PUERTA[0]) * k);
      gl.uniform1f(unif(pr, "uPx"), px); gl.uniform1f(unif(pr, "uD"), dpr); gl.uniform1f(unif(pr, "uLa"), LINEAS * (1 + 0.3 * chico));
      gl.drawArrays(modo, 0, n);
    });
  }

  function fotograma(ahora) {
    raf = requestAnimationFrame(fotograma);
    const busy = caja.classList.contains("busy");
    if (FPS_CALM && !busy && k < 0.02 && ahora - ultimo < FPS_CALM) return;
    const dt = Math.min((ahora - ultimo) / 1000, 0.1); ultimo = ahora;  // tras saltar: el dt incluye los fotogramas saltados
    k += ((busy ? 1 : 0) - k) * (1 - Math.exp(-dt / TAU_K));
    // ángulo y fase se integran con dt: al cambiar de ritmo no dan saltos
    ang += (GIRO[0] + (GIRO[1] - GIRO[0]) * k) * dt * Math.PI / 180;
    fase = (fase + (CHISPA[0] + (CHISPA[1] - CHISPA[0]) * k) * dt) % 1; reloj += dt;  // acotada: el shader es mediump
    dibuja();
  }

  function arranca() {
    cancelAnimationFrame(raf); raf = 0;
    if (gl.isContextLost()) return;  // ya se ve el SVG
    if (reducir.matches) { k = 0; ang = 25 * Math.PI / 180; fase = 0.09; reloj = 0; dibuja(); return; }  // fotograma fijo
    ultimo = performance.now(); raf = requestAnimationFrame(fotograma);
  }

  function ajusta() {
    const l = Math.round(Math.min(caja.clientWidth, caja.clientHeight));
    if (!l || l === lado) return;
    lado = l; dpr = Math.min(2, Math.max(1.5, devicePixelRatio || 1));
    canvas.style.width = canvas.style.height = l + "px"; canvas.width = canvas.height = Math.round(l * dpr);
    if (!raf) dibuja();  // quieto (reducir movimiento): se repinta al cambiar de tamaño
  }

  canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); cancelAnimationFrame(raf); raf = 0; caja.removeAttribute("data-3d"); });
  new ResizeObserver(ajusta).observe(caja);
  reducir.addEventListener("change", arranca);
  caja.setAttribute("data-3d", ""); ajusta(); arranca();
})();
