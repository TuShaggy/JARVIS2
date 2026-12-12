/* Modo contenido: el escenario con las vistas que manda `vista` (docs/CONTRATO.md). Portado de docs/diseno/demo-v2.html.
   Usa $ (comun.js), el, esNumero y quieto (panel.js) y Markdown.colorear. Todo texto entra con textContent; nunca HTML. */
const Vistas = (() => {
  const NOMBRES = { carpetas: "Carpetas", codigo: "Código" };
  const abiertas = new Map();  // nombre -> { caja, titulo, porque }
  let actual = null;      // la que se ve
  let delCerebro = null;  // la última que pidió el cerebro: solo se cambia solo cuando pide otra distinta
  const lista = (x) => (Array.isArray(x) ? x : []).filter((e) => e && typeof e === "object");
  const texto = (x) => x == null ? "" : String(x);

  function cabecera(solo) {
    const v = abiertas.get(actual), porque = $("porque");
    $("vista-tipo").textContent = NOMBRES[actual].toUpperCase();
    $("vista-titulo").textContent = v.titulo;
    porque.replaceChildren();
    if (!solo) porque.textContent = "Lo has abierto tú.";
    else if (v.porque) porque.append(el("b", "", "He cambiado aquí solo:"), " " + v.porque);
    $("vistas").replaceChildren(...[...abiertas.keys(), ""].map((nombre) => {
      const b = el("button", nombre ? "" : "x", NOMBRES[nombre] || "✕");
      b.type = "button";
      b.dataset.v = nombre;
      if (nombre === actual) b.setAttribute("aria-current", "true");
      if (!nombre) b.setAttribute("aria-label", "Volver a la esfera");
      return b;
    }));
  }
  function mostrar(nombre, solo) {
    actual = nombre;
    for (const [n, v] of abiertas) v.caja.hidden = n !== nombre;
    cabecera(solo);
    $("escenario").classList.add("on");
    $("cerebro").setAttribute("data-contenido", "");  // la esfera se va a la esquina
  }
  function ocultar() {
    actual = null;
    $("escenario").classList.remove("on");
    $("cerebro").removeAttribute("data-contenido");
  }

  /* Código: a la izquierda los bloques con su estado; a la derecha solo se escriben las líneas nuevas. */
  function codigo(caja, datos, titulo) {
    if (!caja.firstChild) {
      const fuente = el("div", "fuente");
      fuente.tabIndex = 0;
      fuente.addEventListener("animationstart", (e) => {  // la vista sigue a la línea que se está escribiendo
        if (!e.target.classList.contains("t")) return;
        const abajo = e.target.parentElement.offsetTop + e.target.offsetHeight + 16 - fuente.clientHeight;
        if (abajo > fuente.scrollTop) fuente.scrollTop = abajo;
      });
      caja.className = "cv";
      caja.append(el("ol", "bloques"), fuente);
    }
    const [indice, fuente] = caja.children, bloques = lista(datos.bloques);
    const extension = titulo.split(".").pop();  // de ahí salen los comentarios del coloreado
    while (indice.children.length > bloques.length) { indice.lastChild.remove(); fuente.lastChild.remove(); }
    let nuevas = 0;
    bloques.forEach((b, i) => {
      let li = indice.children[i], trozo = fuente.children[i];
      if (!li) {
        li = el("li");
        li.append(el("b"), el("small"), el("span", "bb"));
        li.lastChild.append(el("i"));
        indice.append(li);
        trozo = fuente.appendChild(el("div"));
        trozo.lineas = [];
      }
      const lineas = (Array.isArray(b.lineas) ? b.lineas : []).map(texto), escritas = lineas.filter((l) => l.trim()).length;
      li.className = b.estado === "hecho" ? "done" : b.estado === "en_curso" ? "now" : "";
      li.children[0].textContent = texto(b.nombre);
      li.children[1].textContent = b.estado === "hecho" ? `ESCRITO · ${escritas} ${escritas === 1 ? "LÍNEA" : "LÍNEAS"}`
        : b.estado === "en_curso" ? "ESCRIBIENDO…" : "PENDIENTE";
      if (trozo.lineas.some((l, j) => l !== lineas[j])) { trozo.replaceChildren(); trozo.lineas = []; }  // reescrito: de nuevo
      for (const l of lineas.slice(trozo.lineas.length)) {
        const fila = el("div", "ln"), t = el("span", "t");
        Markdown.colorear(t, l || " ", extension);
        t.style.setProperty("--st", Math.max(1, l.length));
        t.style.animationDelay = Math.min(nuevas++, 40) * 0.14 + "s";
        fila.append(el("span", "n"), t);
        trozo.append(fila);
      }
      trozo.lineas = lineas;
      let nota = trozo.querySelector(".nota");
      if (b.nota && lineas.length) {
        if (!nota) {  // debajo de la primera línea con algo escrito
          nota = el("div", "nota");
          nota.append(el("p"));
          trozo.children[Math.max(0, lineas.findIndex((l) => l.trim()))].after(nota);
        }
        nota.firstChild.textContent = texto(b.nota);
      } else if (nota) nota.remove();
    });
    if (quieto.matches) fuente.scrollTop = 1e6;
  }

  /* Carpetas: constelación. El origen es una nube de puntos y las carpetas, un árbol; los archivos nuevos viajan como chispas. */
  const svg = (etiqueta, atributos, padre) => {
    const n = document.createElementNS(document.querySelector("svg").namespaceURI, etiqueta);  // el de los SVG del HTML
    for (const k in atributos) n.setAttribute(k, atributos[k]);
    if (padre) padre.append(n);
    return n;
  };
  const rotulo = (padre, x, y, clase, t) => { svg("text", { x, y, class: clase }, padre).textContent = t; return padre.lastChild; };
  const archivos = (n) => esNumero(n) ? `${n} ${n === 1 ? "ARCHIVO" : "ARCHIVOS"}` : "";
  const ORIGEN = [150, 300], CHISPAS = 30;
  // shortcut: se dibujan 40 carpetas como mucho y el resto se cuenta; con más haría falta plegar ramas
  const MAX_CARPETAS = 40;

  function arbol(rutas) {  // ruta -> { padre, hijos, x, y }; las hojas se reparten en vertical y cada padre queda en medio
    const nodos = new Map(), raiz = { hijos: [] };
    let hondo = 1;
    for (const ruta of rutas) {
      const partes = ruta.split("/").slice(0, 6);
      partes.forEach((parte, i) => {
        const clave = partes.slice(0, i + 1).join("/");
        if (nodos.has(clave) || nodos.size >= MAX_CARPETAS) return;
        const padre = i ? nodos.get(partes.slice(0, i).join("/")) : raiz;
        if (!padre) return;
        const nodo = { nombre: parte, padre: i ? padre : null, hijos: [], nivel: i };
        padre.hijos.push(nodo);
        nodos.set(clave, nodo);
        hondo = Math.max(hondo, i);
      });
    }
    const hojas = [...nodos.values()].filter((n) => !n.hijos.length).length;
    let hoja = 0;
    const colocar = (n) => {
      n.hijos.forEach(colocar);
      n.x = 420 + n.nivel * Math.min(200, 440 / hondo);
      n.y = n.hijos.length ? (n.hijos[0].y + n.hijos[n.hijos.length - 1].y) / 2 : 30 + (hoja++ + 0.5) * 540 / hojas;
    };
    raiz.hijos.forEach(colocar);
    return nodos;
  }

  function montar(caja) {
    const lienzo = svg("svg", { viewBox: "0 0 1000 600", preserveAspectRatio: "xMidYMid meet" }, caja);
    const defs = svg("defs", {}, lienzo);
    for (const [id, color] of [["luz-carpeta", "#7FE7EE"], ["luz-origen", "#9CC4FF"]]) {
      const g = svg("radialGradient", { id }, defs);
      for (const [offset, c, opacidad] of [[0, "#fff", 1], [0.4, color, 0.85], [1, color, 0]])
        svg("stop", { offset, "stop-color": c, "stop-opacity": opacidad }, g);
    }
    const capas = ["lineas", "nodos", "chispas", "marca"].map((c) => svg("g", { class: c }, lienzo));
    svg("circle", { r: 4, fill: "#7FE7EE" }, capas[3]);
    svg("text", { x: 10, y: -10, class: "sm" }, capas[3]);
    const leyenda = el("div", "leyenda");
    for (const [color, t] of [["#9CC4FF", "Tus archivos (origen)"], ["#7FE7EE", "Carpetas nuevas"], ["#fff", "Archivo copiándose"]]) {
      const span = el("span", "", t), punto = el("i");
      punto.style.setProperty("--c", color);
      span.prepend(punto);
      leyenda.append(span);
    }
    caja.append(leyenda);
    caja.className = "fv";
    caja.vistos = new Set();
    caja.cuentas = new Map();
    caja.forma = null;
  }

  function nodo(capa, [x, y], radio, luz, nombre, nuevo, grande) {
    const fuera = svg("g", { transform: `translate(${x} ${y})` }, capa), g = svg("g", { class: nuevo ? "pop" : "" }, fuera);
    svg("circle", { r: radio * 2.6, fill: `url(#${luz})`, opacity: 0.35 }, g);
    svg("circle", { r: radio, fill: `url(#${luz})` }, g);
    rotulo(g, radio + 12, 5, grande ? "big" : "", nombre.length > 22 ? nombre.slice(0, 21) + "…" : nombre);
    return rotulo(g, radio + 12, 23, "sm", "");
  }

  function carpetas(caja, datos) {
    if (!caja.firstChild) montar(caja);
    const [lineas, nodos, chispas, marca] = caja.querySelectorAll(":scope > svg > g");
    const entradas = new Map(lista(datos.carpetas).map((c) => [texto(c.ruta).split("/").filter(Boolean).join("/"), c.archivos]));
    entradas.delete("");
    const origen = datos.origen && typeof datos.origen === "object" ? datos.origen : {};
    const puntos = Math.max(0, Math.min(80, esNumero(origen.archivos) ? Math.floor(origen.archivos) : 40));
    const todos = arbol([...entradas.keys()]);
    const forma = JSON.stringify([texto(origen.nombre), puntos, ...todos.keys()]);

    if (forma !== caja.forma) {  // cambia el árbol: se redibuja, y solo lo nuevo entra animado
      caja.forma = forma;
      lineas.replaceChildren();
      nodos.replaceChildren();
      caja.origen = nodo(nodos, ORIGEN, 13, "luz-origen", texto(origen.nombre), !caja.vistos.has(""), true);
      caja.vistos.add("");
      caja.puntos = Array.from({ length: puntos }, (_, i) => {  // reparto fijo: no salta al redibujar
        const a = i * 2.39996, r = 34 + 70 * (i * 0.7549 % 1);
        const p = [ORIGEN[0] + Math.cos(a) * r, ORIGEN[1] + Math.sin(a) * r * 0.9];
        svg("circle", { cx: p[0], cy: p[1], r: 1.6 + i % 3 * 0.7, fill: "#BFD8FF", opacity: 0.4 + i % 5 * 0.12 }, nodos);
        return p;
      });
      let orden = 0;
      for (const [ruta, n] of todos) {
        const nuevo = !caja.vistos.has(ruta), [ax, ay] = n.padre ? [n.padre.x, n.padre.y] : ORIGEN, mx = (ax + n.x) / 2;
        caja.vistos.add(ruta);
        const linea = svg("path", { d: `M${ax} ${ay} C${mx} ${ay} ${mx} ${n.y} ${n.x} ${n.y}`, pathLength: 1, class: nuevo ? "trazo" : "" }, lineas);
        n.sub = nodo(nodos, [n.x, n.y], Math.max(4.5, 10 - n.nivel * 2.5), "luz-carpeta", n.nombre, nuevo, !n.nivel);
        if (nuevo) linea.style.animationDelay = n.sub.parentElement.style.animationDelay = Math.min(orden++, 20) * 0.18 + "s";
      }
      if (entradas.size && [...entradas.keys()].some((r) => !todos.has(r)))
        rotulo(nodos, 420, 592, "sm", `Y ${[...entradas.keys()].filter((r) => !todos.has(r)).length} CARPETAS MÁS`);
      caja.todos = todos;
    }

    caja.origen.textContent = archivos(origen.archivos);
    let lanzadas = 0;
    for (const [ruta, cuantos] of entradas) {
      const n = caja.todos.get(ruta);
      if (!n) continue;
      const antes = caja.cuentas.get(ruta) || 0, sube = esNumero(cuantos) ? Math.floor(cuantos - antes) : 0;
      if (esNumero(cuantos)) caja.cuentas.set(ruta, cuantos);
      let vuelan = 0;
      if (sube > 0 && !quieto.matches && actual === "carpetas" && caja.puntos.length) {
        const camino = [];
        for (let p = n; p; p = p.padre) camino.unshift([p.x, p.y]);
        for (; vuelan < Math.min(sube, 6) && lanzadas < CHISPAS; vuelan++, lanzadas++) {
          const desde = caja.puntos[Math.floor(Math.random() * caja.puntos.length)];
          const chispa = svg("circle", { r: 4, fill: "url(#luz-carpeta)", opacity: 0 }, chispas);
          const vuelo = chispa.animate([desde, ...camino].map(([x, y]) => ({ transform: `translate(${x}px, ${y}px)`, opacity: 1 })),
            { duration: 1250, delay: lanzadas * 90, easing: "ease-out" });
          vuelo.onfinish = () => chispa.remove();
        }
      }
      const sub = n.sub, poner = () => { sub.textContent = archivos(cuantos); };
      if (vuelan) setTimeout(poner, 1250); else poner();  // el contador sube cuando llegan
    }

    const agente = datos.agente && typeof datos.agente === "object" ? datos.agente : {};
    const en = agente.en === "origen" ? { x: ORIGEN[0], y: ORIGEN[1] } : caja.todos.get(texto(agente.en));
    marca.style.opacity = agente.nombre && en ? 1 : 0;
    if (en) marca.style.transform = `translate(${en.x - 6}px, ${en.y - 26}px)`;
    marca.lastChild.textContent = texto(agente.nombre).toUpperCase();
  }

  const PINTA = { carpetas, codigo };

  $("vistas").onclick = (evento) => {
    const b = evento.target.closest("button");
    if (!b) return;
    if (b.dataset.v) mostrar(b.dataset.v, false);
    else ocultar();  // se recuerda lo que pidió el cerebro: sus próximas actualizaciones no la reabren
  };

  return {
    recibir(msg) {
      if (msg.nombre === "ninguna") { delCerebro = null; return ocultar(); }
      if (!Object.hasOwn(PINTA, msg.nombre)) return;  // vista que este HUD no conoce
      const nombre = msg.nombre, v = abiertas.get(nombre) || { caja: el("div") };
      if (!abiertas.has(nombre)) {
        v.caja.hidden = true;
        $("vista-cuerpo").append(v.caja);
        abiertas.set(nombre, v);
      }
      v.titulo = texto(msg.titulo);
      v.porque = texto(msg.por_que);
      const cambia = nombre !== delCerebro;
      delCerebro = nombre;
      if (cambia) mostrar(nombre, true);  // antes de pintar: oculta no se pueden medir ni lanzar chispas
      PINTA[nombre](v.caja, msg.datos && typeof msg.datos === "object" ? msg.datos : {}, v.titulo);
      if (!cambia && actual === nombre) cabecera(true);
    },
    cerrar(olvidar) {  // llega una escena o aprobaciones: tienen que verse
      delCerebro = null;
      ocultar();
      if (olvidar) { abiertas.clear(); $("vista-cuerpo").replaceChildren(); $("vistas").replaceChildren(); }
    },
  };
})();
