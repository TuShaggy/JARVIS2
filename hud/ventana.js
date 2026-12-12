/* Ventana sin barra de Windows: llamadas locales a main.py, fuera del contrato. */
let maximizada = false;
function ventanaMaximizada(si) {  // la llama main.py cada vez que Windows maximiza o restaura
  maximizada = si;
  const nombre = si ? "Restaurar" : "Maximizar";
  $("maximizar").dataset.max = si;
  $("maximizar").setAttribute("aria-label", nombre);
  $("maximizar").title = nombre;
}
const maximizar = () => window.pywebview.api.alternar_maximizar();
$("minimizar").onclick = () => window.pywebview.api.minimizar();
$("maximizar").onclick = maximizar;
$("cerrar-ventana").onclick = () => window.pywebview.api.cerrar();
const cabecera = document.querySelector("header");
const enCabecera = (evento) => evento.target.classList.contains("arrastre");  // no en sus botones
const enMarca = (evento) => evento.target.closest("#abrir");  // el botón J.A.R.V.I.S. también arrastra
cabecera.ondblclick = (evento) => { if (enCabecera(evento)) maximizar(); };  // como la barra de Windows

/* Arrastre propio: el de pywebview solo mueve, y Windows además restaura la ventana maximizada. */
let arrastre = null, seMovio = false;
cabecera.onmousedown = (evento) => {
  if (evento.button === 0 && (enCabecera(evento) || enMarca(evento))) {
    seMovio = false;
    arrastre = { x: evento.clientX, y: evento.clientY, desdeX: evento.screenX, desdeY: evento.screenY, maximizada,
      umbral: enMarca(evento) ? 4 : 0 };  // desde el botón, un clic sin mover abre Configuración
  }
};
addEventListener("mouseup", () => { arrastre = null; setTimeout(() => { seMovio = false; }); });  // el clic llega antes
addEventListener("mousemove", async (evento) => {
  const a = arrastre;
  if (!a || a.esperando) return;
  // como Windows: un clic o un doble clic sin mover no la restaura (ni abre Configuración)
  if (!a.movido && Math.hypot(evento.screenX - a.desdeX, evento.screenY - a.desdeY) < Math.max(a.umbral, a.maximizada ? 6 : 0)) return;
  a.movido = seMovio = true;
  if (a.maximizada) {
    a.esperando = true;
    a.x = await window.pywebview.api.restaurar_bajo_raton(a.x / innerWidth, evento.screenX, evento.screenY - a.y);
    a.maximizada = a.esperando = false;
    return;
  }
  // la hora del evento deja a main.py descartar un movimiento que llegue tarde
  window.pywebview.api.mover(evento.screenX - a.x, evento.screenY - a.y, performance.timeOrigin + evento.timeStamp);
});
