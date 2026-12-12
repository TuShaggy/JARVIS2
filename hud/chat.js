/* Chat: el HUD manda `mensaje` con api.enviar; el cerebro llama a recibir() con cada mensaje de CONTRATO.md. */
function anadir(lista, texto, clase = "") {  // se ven los 4 últimos
  const li = document.createElement("li");
  li.className = clase;
  li.textContent = texto;
  $(lista).append(li);
  while ($(lista).children.length > 4) $(lista).firstChild.remove();
}

/* El cerebro 3D lee data-modo y data-chispa de #cerebro (cerebro3d.js); sin 3D no pasa nada. */
const cerebro = $("cerebro");
const MODOS = { PENSANDO: "pensando", TRABAJANDO: "trabajando" };
let modoBase = "reposo", hablaT = 0;
function hablar(ms) {  // «hablando» dura lo que tardan en entrar las palabras; luego vuelve al modo del último estado
  clearTimeout(hablaT);
  cerebro.dataset.modo = "hablando";
  hablaT = setTimeout(() => { hablaT = 0; cerebro.dataset.modo = modoBase; }, ms);
}

function linea(clase, texto, nivel) {  // un mensaje del chat; devuelve cuánto tardan en entrar sus palabras
  const m = document.createElement("div");
  m.className = "msg " + clase;
  if (nivel) m.dataset.nivel = nivel;
  let palabras = 0;
  if (clase === "ai") {
    const cab = document.createElement("div");
    cab.className = "ah";
    cab.innerHTML = "<i></i>JARVIS<em>RESPONDIENDO</em>";
    m.append(cab);
    Markdown.pintar(m, texto, (donde, trozo) => {  // cada palabra entra un poco después que la anterior
      for (const palabra of trozo.split(/(?<=\s)/)) {
        if (!palabra) continue;
        const span = document.createElement("span");
        span.className = "w";
        span.textContent = palabra;
        span.style.animationDelay = palabras++ * 85 + "ms";
        donde.append(span);
      }
    });
    setTimeout(() => { cab.lastChild.textContent = "LISTO"; }, palabras * 85 + 500);
  } else {  // lo del usuario y los avisos, tal cual
    const p = document.createElement("p");
    p.textContent = texto;
    m.append(p);
  }
  $("log").append(m);
  while ($("log").children.length > 30) $("log").firstChild.remove();
  $("log").scrollTop = 1e6;
  return palabras * 85 + 500;
}

function recibir(msg) {
  if (msg.tipo === "estado") {
    $("estado").textContent = msg.etiqueta;
    $("frase").textContent = msg.frase || "";
    modoBase = MODOS[msg.etiqueta] || "reposo";
    if (!hablaT) cerebro.dataset.modo = modoBase;
  }
  else if (msg.tipo === "escena") escena(msg.nombre, msg.datos);
  else if (msg.tipo === "progreso") progreso(msg);
  else if (msg.tipo === "vista") Vistas.recibir(msg);
  else if (msg.tipo === "aprobaciones") aprobaciones(msg);
  else if (msg.tipo === "pensamiento") {
    anadir("pensamientos", msg.texto, "rise");
    cerebro.dataset.chispa = Date.now();
  }
  else if (msg.tipo === "registro") anadir("registro", `${msg.hora}  ${msg.texto}`);
  else if (msg.tipo === "respuesta_chat") { if (msg.texto) hablar(linea("ai", msg.texto)); }
  else if (msg.tipo === "aviso") linea("aviso", msg.texto, msg.nivel);
  else if (msg.tipo === "gasto") {
    const k = (n) => n < 1000 ? n : (n / 1000).toLocaleString("es", { maximumFractionDigits: 1 }) + "K";  // 1500 -> 1,5K
    $("gasto").textContent = `HOY · ${msg.mensajes} DE ${msg.tope_mensajes} MENSAJES`;
    $("tokens").textContent = `${k(msg.tokens)} DE ${k(msg.tope_tokens)} TOKENS`;
    const uso = Math.max(msg.mensajes / (msg.tope_mensajes || 1), msg.tokens / (msg.tope_tokens || 1));
    $("uso").style.width = Math.min(100, uso * 100) + "%";
    $("gasto").dataset.tipo = uso >= 0.8 ? "atencion" : "";
    gastoHoy = msg;
    for (const p of document.querySelectorAll("[data-suscripcion]")) pintarSuscripcion(p);
  }
}

$("chips").onclick = (evento) => {
  const boton = evento.target.closest("button");
  if (!boton) return;
  $("mensaje").value = boton.textContent;
  $("chat").requestSubmit();
};

$("chat").onsubmit = async (evento) => {
  evento.preventDefault();
  const texto = $("mensaje").value.trim();
  if (!texto || $("mensaje").disabled) return;
  linea("me", texto);
  $("mensaje").value = "";
  $("mensaje").disabled = $("enviar").disabled = true;
  botones(false);  // que no se apruebe una ficha que está a punto de cambiar
  try {
    await window.pywebview.api.enviar({ tipo: "mensaje", texto, por_voz: false });
  } catch {  // el cerebro no puede contestar: lo dice el HUD
    recibir({ tipo: "aviso", texto: "No se pudo hablar con el cerebro", nivel: "fallo" });
    recibir({ tipo: "estado", etiqueta: "EN ESPERA", frase: "" });
  }
  $("mensaje").disabled = $("enviar").disabled = false;
  botones(true);
  $("mensaje").focus();
};
