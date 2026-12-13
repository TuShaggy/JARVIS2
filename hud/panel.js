/* Panel derecho: lo pinta escena() con lo que manda el cerebro. Todo texto entra con textContent; nunca HTML. */
const PASOS = ["pensar", "ficha", "equipo", "construir", "listo"];
const principal = $("lateral"), panel = $("panel");
const quieto = matchMedia("(prefers-reduced-motion: reduce)");
const botones = (si) => { for (const b of panel.querySelectorAll("button[data-opcion]")) b.disabled = !si; };
const esNumero = (n) => typeof n === "number" && isFinite(n);
const eur = (n) => n.toLocaleString("es", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " €";
const COLORES = ["#7FE7EE", "#6FA8FF", "#5FD39A"];  // reparto por modelo, como la demo
let gastoHoy = null, previsto = null, orden = 0;

function el(etiqueta, clase, texto) {
  const n = document.createElement(etiqueta);
  if (clase) n.className = clase;
  if (texto != null) n.textContent = texto;
  return n;
}
function bloque(z, hijos, clase = "") {  // cada bloque a su profundidad y un poco después que el anterior
  const b = el("div", "blk " + clase);
  b.style.setProperty("--z", z + "px");
  b.style.setProperty("--d", (orden++ * 0.12).toFixed(2) + "s");
  b.append(...hijos.filter(Boolean));
  return b;
}
function encabezado(titulo) {
  const sh = el("div", "sh"), t = el("span", "", titulo);
  t.dataset.dec = "";
  sh.append(el("i"), t);
  return sh;
}
function dato(z, titulo, texto) {
  if (!texto) return null;  // lo que no llega no se pinta
  const dl = el("dl");
  dl.append(el("dt", "", titulo), el("dd", "", String(texto)));
  return bloque(z, [dl]);
}
function plegado(titulo, texto) {
  const d = el("details");
  d.append(el("summary", "", titulo), el("p", "", String(texto)));
  return d;
}
function acciones(...opciones) {
  const fila = el("div", "acts");
  fila.style.setProperty("--d", (orden++ * 0.12).toFixed(2) + "s");
  opciones.forEach(([opcion, texto], i) => {
    const b = el("button", i ? "act ghost" : "act", texto);
    b.type = "button";
    b.dataset.opcion = opcion;
    fila.append(b);
  });
  return fila;
}
function pintarSuscripcion(p) {  // los mensajes de hoy salen de `gasto`; sin él, solo «incluido»
  p.replaceChildren("Con tu suscripción: ", el("b", "", "incluido"));
  if (gastoHoy && esNumero(gastoHoy.mensajes) && esNumero(gastoHoy.tope_mensajes))
    p.append(` · ${gastoHoy.mensajes} de tus ${gastoHoy.tope_mensajes} mensajes de hoy`);
}
function bloqueCoste(titulo, coste, nota) {
  if (!coste || !esNumero(coste.eur)) return null;
  const big = el("div", "big"), cifra = el("b", "", eur(coste.eur)), sub = el("p", "sub");
  cifra.dataset.cuenta = coste.eur;
  big.append(cifra);
  if (nota) big.append(el("span", "", nota));
  sub.dataset.suscripcion = "";
  pintarSuscripcion(sub);
  const hijos = [el("p", "lbl", titulo), big, sub];
  const partes = (Array.isArray(coste.partes) ? coste.partes : []).filter((p) => p && esNumero(p.eur) && p.eur > 0);
  if (partes.length) {
    const total = partes.reduce((s, p) => s + p.eur, 0), seg = el("div", "seg"), leyenda = el("div", "legend");
    partes.forEach((p, i) => {
      const color = COLORES[i % COLORES.length], barra = el("i"), punto = el("i");
      barra.style.setProperty("--w", (p.eur / total * 100).toFixed(1) + "%");
      barra.style.setProperty("--c", color);
      punto.style.setProperty("--c", color);
      const nombre = [p.modelo, p.para].filter(Boolean).join(" ");
      const linea = el("span", "", `${nombre.charAt(0).toUpperCase() + nombre.slice(1)} ${eur(p.eur)}`);
      linea.prepend(punto);
      seg.append(barra);
      leyenda.append(linea);
    });
    hijos.push(seg, leyenda);
  }
  return bloque(38, hijos, "cost");
}
const tokens = (c) => c && esNumero(c.tokens) ? `≈ ${Math.round(c.tokens / 1000).toLocaleString("es")} mil tokens` : "";

const PINTA = {
  ficha: (d) => {
    previsto = d.coste && esNumero(d.coste.eur) ? d.coste.eur : null;
    return [bloque(46, [encabezado("FICHA DEL PROYECTO")]), dato(22, "LO QUE HE ENTENDIDO", d.entendido), dato(16, "LO QUE SUPONGO", d.supuesto),
      dato(12, "IDEAS QUE NO DIJISTE", d.ideas), dato(10, "LO QUE NO HARÉ", d.no_hare),
      bloqueCoste("COSTE ESTIMADO SI FUERA POR API", d.coste, tokens(d.coste)),
      acciones(["vale", "Aprobar ficha"], ["cambiar", "Cambiar algo"])];
  },
  equipo: (d) => {
    const lista = el("ul", "equipo");
    for (const a of Array.isArray(d.agentes) ? d.agentes : []) {
      const li = el("li");
      li.append(el("b", "", (a && a.nombre) || ""), el("span", "", (a && a.para) || ""));
      if (a && a.instrucciones) li.append(plegado(["Instrucciones", a.modelo].filter(Boolean).join(" · "), a.instrucciones));
      lista.append(li);
    }
    return [bloque(46, [encabezado("EQUIPO")]), d.texto && bloque(22, [el("p", "texto", d.texto)]), lista.children.length && bloque(16, [lista]),
      d.reglas && bloque(10, [plegado("Reglas que siguen todos", d.reglas)]),
      d.pregunta && acciones(["crear", "Crear y aprobar"], ["no", "Ahora no"])];
  },
  construir: () => {
    const total = el("div", "total"), barra = el("div", "pbar"), gastado = el("p", "running"), tareas = el("ol", "steps");
    total.append(el("b", "", "0%"), el("span", "", "DEL PROYECTO"));
    total.firstChild.id = "pct";
    barra.append(el("b"));
    barra.firstChild.id = "pbar";
    gastado.id = "gastado";
    gastado.hidden = true;
    tareas.id = "tareas";
    const lista = bloque(16, [tareas]);
    lista.hidden = true;
    return [bloque(46, [encabezado("CONSTRUYENDO")]), bloque(34, [total, barra, gastado]), lista];
  },
  listo: (d) => {
    const titulo = d.titulo ? el("h2", "", d.titulo) : null;
    if (titulo) titulo.dataset.dec = "";
    const salida = dato(12, "SALIDA DEL PROGRAMA", d.salida);
    if (salida) salida.classList.add("salida");
    return [bloque(46, [encabezado("LISTO"), titulo], "listo"), dato(20, "RESULTADO", d.texto), dato(16, "PRUEBA", d.prueba), salida,
      bloqueCoste("COSTE REAL SI FUERA POR API", d.coste, esNumero(d.previsto_eur) ? `previsto ${eur(d.previsto_eur)}` : ""),
      acciones(["nuevo", "Nuevo encargo"])];
  },
};

const GLIFOS = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ0123456789#%&/<>";
function decorar(raiz) {  // títulos que se descifran y cifras que cuentan desde cero; cada una solo una vez
  for (const t of raiz.querySelectorAll("[data-dec]")) {
    t.removeAttribute("data-dec");
    if (quieto.matches) continue;
    const texto = t.textContent;
    let f = 0;
    const id = setInterval(() => {
      f++;
      t.textContent = f >= 16 ? texto : [...texto].map((c, i) => c === " " || i < f * texto.length / 16 ? c : GLIFOS[Math.random() * GLIFOS.length | 0]).join("");
      if (f >= 16) clearInterval(id);
    }, 32);
  }
  for (const b of raiz.querySelectorAll("[data-cuenta]")) {
    const hasta = Number(b.dataset.cuenta), t0 = performance.now() + 450;
    b.removeAttribute("data-cuenta");
    if (quieto.matches) continue;
    const paso = (ahora) => {
      const k = Math.max(0, Math.min(1, (ahora - t0) / 1300));
      b.textContent = eur(hasta * (1 - (1 - k) ** 3));
      if (k < 1) requestAnimationFrame(paso);
    };
    requestAnimationFrame(paso);
  }
}

function escena(nombre, datos) {
  const actual = PASOS.indexOf(nombre);
  if (actual < 0 && nombre !== "reposo") return;  // escena que este HUD no conoce
  datos = datos && typeof datos === "object" ? datos : {};
  principal.dataset.escena = nombre;
  Vistas.cerrar(nombre === "reposo");
  cancelarTodo();
  const apr = nombre === "reposo" ? null : $("apr");  // las aprobaciones pendientes siguen a la vista al cambiar de escena
  const bloques = actual < 0 || nombre === "pensar" ? [] : PINTA[nombre](datos).filter(Boolean);  // pensar lo cuentan la esfera y sus pensamientos
  orden = 0;
  panel.replaceChildren(...bloques, ...(apr ? [apr] : []));
  mostrarPanel();
  if (nombre === "pensar" || nombre === "reposo") $("pensamientos").replaceChildren();
  if (nombre === "reposo" || nombre === "ficha") $("registro").replaceChildren();  // una ficha nueva no hereda el «aprobada» de la anterior
  if (nombre === "reposo" || nombre === "listo") agentes([]);  // al terminar vuelven a la esfera
  decorar(panel);
}
function mostrarPanel() {
  panel.hidden = !panel.children.length;
  $("cerebro").toggleAttribute("data-tarjeta", !panel.hidden);  // la esfera se aparta a la izquierda
}

function progreso(msg) {
  if (!$("tareas")) return;  // solo se pinta construyendo
  const pct = Math.max(0, Math.min(100, Math.round(Number(msg.porcentaje) || 0)));
  $("pct").textContent = pct + "%";
  $("pbar").style.width = pct + "%";
  const c = msg.coste, gastado = $("gastado");
  gastado.hidden = !(c && esNumero(c.eur));
  if (!gastado.hidden) gastado.replaceChildren("Gastado si fuera por API: ", el("b", "", eur(c.eur)), esNumero(previsto) ? ` de ${eur(previsto)} previstos` : "");
  const tareas = (Array.isArray(msg.tareas) ? msg.tareas : []).filter((t) => t && typeof t === "object");
  $("tareas").replaceChildren(...tareas.map((t) => {
    const li = el("li", t.estado === "hecho" ? "done" : t.estado === "en_curso" ? "now" : "", t.nombre || "");
    if (t.agente) li.append(el("em", "", t.agente));
    return li;
  }));
  $("tareas").parentElement.hidden = !tareas.length;
  agentes(tareas);
}

/* Agentes: uno por cada `agente` de las tareas. Su tarea es la que está en curso y su avance, (hechas + ½ en curso) / total. */
function agentes(tareas) {
  const cuentas = new Map();
  for (const t of tareas) {
    if (!t.agente) continue;
    const nombre = String(t.agente), a = cuentas.get(nombre) || { total: 0, hecho: 0, tarea: "" };
    a.total++;
    if (t.estado === "hecho") a.hecho++;
    if (t.estado === "en_curso") { a.hecho += 0.5; a.tarea = t.nombre || ""; }
    cuentas.set(nombre, a);
  }
  const lista = $("agentes");
  for (const li of lista.querySelectorAll("li:not([data-sale])")) {
    const a = cuentas.get(li.dataset.agente);
    if (a && a.hecho < a.total) continue;
    li.dataset.sale = "";  // cerebro3d.js la devuelve a la esfera; luego se quita
    setTimeout(() => li.remove(), 1000);
  }
  for (const [nombre, a] of cuentas) {
    if (a.hecho >= a.total) continue;
    let li = [...lista.querySelectorAll("li:not([data-sale])")].find((x) => x.dataset.agente === nombre);
    if (!li) {
      li = el("li", "", "AGENTE");
      li.dataset.agente = nombre;
      li.append(el("b", "", nombre), el("span", "task"), el("span", "ab"));
      li.lastChild.append(el("i"));
      lista.append(li);
    }
    li.querySelector(".task").textContent = a.tarea;
    li.querySelector(".ab i").style.width = Math.round(a.hecho / a.total * 100) + "%";
  }
}


panel.onclick = async (evento) => {
  const boton = evento.target.closest("button");
  if (!boton || boton.disabled) return;
  if ("todo" in boton.dataset) return aprobarTodo(boton);
  if ("si" in boton.dataset) return aprobar(boton.closest("li"), boton.dataset.si === "true");
  const { opcion } = boton.dataset;
  if (!opcion) return;
  botones(false);  // un solo clic: vuelven al llegar otra escena o al terminar el envío
  if (opcion === "cambiar") $("mensaje").focus();
  try {
    await window.pywebview.api.enviar({ tipo: "respuesta", a: principal.dataset.escena, opcion });
  } catch {
    recibir({ tipo: "aviso", texto: "No se pudo hablar con el cerebro" });
  }
  botones(true);
};
addEventListener("pointermove", (evento) => {  // el panel se inclina con el ratón, siempre hacia la esfera
  if (quieto.matches || evento.target.closest("#panel button")) return;  // sobre un botón el panel se queda quieto: si se mueve, el botón se escapa del ratón
  panel.style.setProperty("--ry", (-5 + (evento.clientX / innerWidth - 0.5) * 10).toFixed(2) + "deg");
  panel.style.setProperty("--rx", (-(evento.clientY / innerHeight - 0.5) * 6).toFixed(2) + "deg");
});
