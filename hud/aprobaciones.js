/* Aprobaciones: ✓ / ✕ una a una, o «Aprobar todo» con un segundo clic que lo confirma. */
function aprobaciones(msg) {
  // el anterior aún se está yendo: se espera, para que vuele y un doble clic no decida el proyecto siguiente
  if ($("apr") && !pendientes().length) return void setTimeout(() => { $("apr")?.remove(); aprobaciones(msg); }, 1000);
  cancelarTodo();
  Vistas.cerrar();
  if ($("apr")) $("apr").remove();
  const items = (Array.isArray(msg.items) ? msg.items : []).filter((i) => i && i.id != null);
  if (items.length) {
    const lista = el("ul");
    for (const i of items) {
      const li = el("li"), texto = el("span", "", i.que || "");
      li.dataset.id = JSON.stringify(i.id);  // vuelve al cerebro tal cual llegó
      const detalle = [i.por_que, esNumero(i.coste) ? eur(i.coste) : i.coste].filter(Boolean).join(" · ");
      if (detalle) texto.append(el("small", "", detalle));
      li.append(texto);
      for (const [si, signo, nombre] of [[true, "✓", "Aprobar"], [false, "✕", "Rechazar"]]) {
        const b = el("button", "", signo);
        b.type = "button";
        b.dataset.si = si;
        b.setAttribute("aria-label", `${nombre}: ${i.que || ""}`);
        li.append(b);
      }
      lista.append(li);
    }
    const cab = encabezado("APROBACIONES"), todo = el("button", "act", "Aprobar todo"), fila = el("div", "acts");
    cab.append(el("em"));
    todo.type = "button";
    todo.dataset.todo = "";
    fila.append(todo);
    orden = 0;
    const apr = bloque(60, [cab, msg.proyecto ? el("p", "lbl", msg.proyecto) : null, lista, fila], "apr");
    apr.id = "apr";
    panel.append(apr);
    contar();
    decorar(apr);
  }
  mostrarPanel();
}
const pendientes = () => $("apr") ? [...$("apr").querySelectorAll("li:not([data-hecho])")] : [];
function contar() {
  const n = pendientes().length;
  if (!$("apr")) return;
  $("apr").querySelector(".sh em").textContent = n === 1 ? "1 PENDIENTE" : `${n} PENDIENTES`;
  if (!n) {
    const apr = $("apr");
    setTimeout(() => { if (apr.isConnected && !pendientes().length) { apr.remove(); mostrarPanel(); } }, quieto.matches ? 0 : 1000);
  }
}
async function aprobar(li, si) {
  if (!li.isConnected || "hecho" in li.dataset) return;
  li.dataset.hecho = "";
  for (const b of li.querySelectorAll("button")) b.disabled = true;
  try {
    await window.pywebview.api.enviar({ tipo: "aprobar", id: JSON.parse(li.dataset.id), si });
  } catch {
    delete li.dataset.hecho;
    for (const b of li.querySelectorAll("button")) b.disabled = false;
    return recibir({ tipo: "aviso", texto: "No se pudo hablar con el cerebro", nivel: "fallo" });
  }
  li.classList.add(si ? "ok" : "ko");  // las aprobadas vuelan hacia la esfera
  contar();
}
let confirmar = null;  // { lis, boton, plazo } entre el primer y el segundo clic de «Aprobar todo»
function cancelarTodo() {
  if (!confirmar) return;
  clearTimeout(confirmar.plazo);
  delete confirmar.boton.dataset.confirmar;
  confirmar.boton.textContent = "Aprobar todo";
  confirmar = null;
}
async function aprobarTodo(boton) {
  if (!confirmar) {
    const lis = pendientes();
    if (!lis.length) return;
    confirmar = { lis, boton, plazo: setTimeout(cancelarTodo, 4000) };
    boton.dataset.confirmar = "";
    boton.textContent = lis.length === 1 ? "¿Aprobarla? Pulsa otra vez" : `¿Aprobar las ${lis.length}? Pulsa otra vez`;
    return;
  }
  const { lis } = confirmar;  // solo las que estaban en pantalla en el primer clic
  cancelarTodo();
  for (const li of lis) await aprobar(li, true);
}
addEventListener("keydown", (evento) => { if (evento.key === "Escape") cancelarTodo(); });
