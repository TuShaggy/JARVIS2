/* La clave solo va hacia Python; de vuelta llega únicamente el estado. */
const ESTADOS = {
  guardada: ["guardada", "Clave guardada"],
  guardada_sin_vaciar: ["falta", "Guardada. Vacía tú el portapapeles"],
  falta: ["falta", "Falta la clave"],
  error: ["error", "No se pudo. Mínimo 8 caracteres, una línea"],
};

const CONEXION = {
  comprobando: ["", "Comprobando…"],
  listo_suscripcion: ["guardada", "Listo. Usas tu suscripción"],
  listo_api: ["guardada", "Listo. Usas tu clave de API (de pago)"],
  sin_claude_code: ["falta", "Claude Code no está instalado"],
  sin_sesion: ["falta", "Sin sesión. Entra en Claude Code"],
  no_es_suscripcion: ["error", "Rechazado: Claude Code usa clave o token"],
  falta_clave: ["falta", "Falta la clave de Anthropic"],
  clave_no_valida: ["error", "Anthropic rechaza la clave"],
  sin_conexion: ["falta", "Sin conexión. Revisa internet"],
  limite: ["falta", "Límite de uso. Prueba más tarde"],
  error: ["error", "No se pudo comprobar"],
};
const radios = document.querySelectorAll('input[name="proveedor"]');
let vuelta = 0;  // una respuesta antigua que llegue tarde se descarta

async function conexion(elegido) {
  const esta = ++vuelta;
  const pon = (clave) => {
    const [tipo, texto] = CONEXION[clave] || CONEXION.error;
    $("estado-conexion").dataset.tipo = tipo;
    $("estado-conexion").textContent = texto;
  };
  pon("comprobando");
  $("comprobar").setAttribute("aria-disabled", "true");
  let estado = "error", proveedor;
  try {
    const api = window.pywebview.api;
    const actual = elegido ? await api.elegir_proveedor(elegido) : await api.conexion();
    if (esta !== vuelta) return;
    proveedor = actual.proveedor;
    for (const radio of radios) {
      radio.checked = radio.value === proveedor;
      if (radio.value === "api") radio.disabled = !actual.hay_clave;
    }
    $("pista-api").hidden = actual.hay_clave;
    estado = await api.comprobar_conexion();
  } catch {}
  if (esta !== vuelta) return;
  $("punto").dataset.tipo = estado === "listo" ? "listo" : "falta";
  $("conexion-txt").textContent = estado === "listo" ? "CONECTADO · CLAUDE" : "SIN CONECTAR · CLAUDE";
  pon(estado === "listo" ? "listo_" + proveedor : estado);
  $("comprobar").removeAttribute("aria-disabled");
}

for (const radio of radios) {
  radio.onchange = () => {
    if (radio.value === "api" && !confirm("Con la clave de API pagas por cada uso. ¿Usarla?")) return conexion();
    conexion(radio.value);
  };
}
$("comprobar").onclick = () => {
  if (!$("comprobar").hasAttribute("aria-disabled")) conexion();
};

function pintar(donde, estado) {
  const [tipo, texto] = ESTADOS[estado] || ESTADOS.error;
  donde.dataset.tipo = tipo;
  donde.textContent = texto;
}

function fila({ nombre, etiqueta, estado }) {
  const form = $("fila").content.firstElementChild.cloneNode(true);
  const [label, input, linea] = ["label", "input", ".estado"].map((q) => form.querySelector(q));
  label.textContent = etiqueta;
  label.htmlFor = input.id = "clave-" + nombre;
  pintar(linea, estado);

  async function guardar(clave) {
    let nuevo = "error";
    try { nuevo = await window.pywebview.api.guardar_clave(nombre, clave); } catch {}
    pintar(linea, nuevo);
    if (nombre === "anthropic") conexion();
  }
  form.querySelector(".borrar").onclick = () => {
    if (confirm(`¿Borrar la clave de ${etiqueta}?`)) guardar("");
  };
  form.onsubmit = (evento) => {
    evento.preventDefault();
    const clave = input.value;
    input.value = "";
    guardar(clave);
  };
  return form;
}

$("abrir").onclick = async () => {
  if (seMovio) return;  // fue un arrastre de la ventana, no un clic
  $("claves").replaceChildren();
  $("aviso").textContent = "";
  $("config").showModal();
  conexion();
  try {
    const lista = await window.pywebview.api.lista_claves();
    $("claves").replaceChildren(...lista.map(fila));
  } catch { $("aviso").textContent = "No se pudieron cargar las claves"; }
};
if (window.pywebview && window.pywebview.api) conexion(); else addEventListener("pywebviewready", () => conexion());  // el punto de la cabecera
$("config").onclose = () => { $("claves").replaceChildren(); };  // no queda nada escrito
