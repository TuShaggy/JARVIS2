# Estilo del HUD

Referencia visual exacta: `docs/diseno/demo-v2.html` (ábrela en el navegador; usa los botones de abajo a la derecha para ver cada paso). Si algo de este documento y la demo no coinciden, manda la demo, salvo en la esfera: la demo aún tiene filamentos.

La demo carga Three.js y la fuente desde internet solo porque es una demo. En JARVIS todo va copiado dentro del proyecto (`hud/lib/` y `hud/fuentes/`).

## Idea general

- Una sola ventana. El cerebro es el protagonista; la información flota a su alrededor **sin cajas ni ventanas**.
- Dos modos:
  - **Conversación**: esfera grande en el centro; ficha, progreso, aprobaciones y resultado flotan a la derecha.
  - **Contenido**: la esfera se encoge a la esquina izquierda (con sus agentes) y se abre un escenario grande para carpetas, código, correo, web o vídeo.
- **JARVIS cambia de vista solo** según lo que hace, y lo dice arriba ("He cambiado aquí solo: …"). El usuario también puede cambiar con los botones de vistas abiertas o con ✕ para volver a la esfera.

## Colores

| Uso | Color |
|---|---|
| Fondo | `#04070D` |
| Acento (cian) | `#7FE7EE` |
| Texto | `#EAF3F8` / `#D3E2EB` |
| Texto secundario | `#9FB6C4` |
| Texto apagado | `#5E7484` |
| Hecho | `#5FD39A` |
| Atención / aprobaciones | `#FFC46E` |
| Rechazado | `#FF8A8A` |

## Letras

- **Una sola fuente en todo: Space Grotesk** (300 para texto y títulos, 400–500 para etiquetas). Lo que escribe el usuario y lo que responde JARVIS se ven igual; solo cambian color y alineación.
- Etiquetas: 9–11 px, mayúsculas, espaciado ancho.
- Única excepción: el código, en fuente de ancho fijo (Cascadia Mono / Consolas).

## Cerebro

- Esfera de ~10.000 partículas: corteza y relleno interior de puntos finos que derivan suavemente; algunos destellan con la actividad. **Sin filamentos al centro, sin malla de puntos unidos, sin anillos que orbitan, sin líneas sueltas.**
- Brillo real (bloom) moderado y núcleo suave; halo azul pequeño detrás.
- Estados: reposo (calmado), pensando (se contrae y acelera), trabajando, hablando (las partículas vibran como una voz). Cambios graduales.
- **Agentes**: brotan de la esfera como bolitas de partículas unidas por una fibra con una chispa que viaja; nombre, tarea y barra de progreso debajo. Al terminar vuelven a entrar en la esfera.
- Fondo: estrellas que viajan hacia la pantalla; van más rápido cuando piensa o trabaja.
- Con «reducir movimiento», todo quieto.

## Pantalla

- Arriba a la izquierda: `J.A.R.V.I.S.` y un punto de estado. Al pasar el ratón: conexión y gasto de hoy. Nada más (sin hora, sin carteles fijos).
- Arriba a la derecha: libre para minimizar, maximizar y cerrar.
- Bajo la esfera: el estado (EN ESPERA, PENSANDO…) y sus pensamientos.
- **Chat**: abajo a la izquierda, columna estrecha, sin caja (solo un fundido oscuro detrás y una línea fina a la izquierda). Mensajes que entran desenfocados; sugerencias en pastillas solo con el chat vacío; línea de luz para escribir y micrófono con barras.

## Panel derecho (ficha, construyendo, aprobaciones, listo)

- Sin caja: bloques sueltos con una línea de luz a la izquierda que se dibuja al aparecer.
- En 3D: inclinado hacia la esfera, se mueve con el ratón, cada bloque a una profundidad distinta.
- Entradas animadas: bloques que llegan desenfocados, títulos que se «descifran», cifras que cuentan desde cero.
- **Coste**: en la ficha, coste estimado si fuera por API con reparto por modelo; durante la construcción, lo gastado; al final, el real frente al previsto. Siempre con "Con tu suscripción: incluido · N de tus 50 mensajes de hoy".
- Aprobaciones en ámbar, juntas: ✓ / ✕ una a una o «Aprobar todo». Las aprobadas vuelan hacia la esfera.
- Sin línea que una la esfera con el panel.

## Vistas de contenido

- **Carpetas**: constelación. Origen como nube de puntos (cada punto, un archivo), carpetas nuevas como nodos unidos por líneas que se dibujan; los archivos viajan como chispas a su destino y los contadores suben. Una marca con el nombre del agente que trabaja ahí.
- **Código**: a la izquierda, bloques con nombre en castellano y su estado; a la derecha, el código escribiéndose línea a línea con colores y, entre medias, notas que explican qué hace cada parte.
- **Correo**: tres columnas (importante, para responder, puede esperar) con resumen de JARVIS; borrador de respuesta cuyo «Enviar» va a la bandeja de aprobaciones.

## Botones

- Principal: pastilla con borde cian y degradado suave. Secundario: solo texto.
- Mínimo 32–40 px de alto.

## Movimiento

- Entradas de 0,5–0,8 s con curva suave (`cubic-bezier(.2,.7,.2,1)`).
- Todo se detiene si el sistema pide reducir el movimiento.
- Rendimiento: con la esfera pequeña en la esquina, bajar partículas y brillo.
