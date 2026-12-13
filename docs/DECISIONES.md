# Decisiones

## 2026-12-07 — Arranque de JARVIS 2

- **Proyecto nuevo en vez de seguir el anterior.** El JARVIS anterior creció a unas 45.000 líneas sin un objetivo que lo frenara, con el HUD y el cerebro mezclados. Se guarda como almacén de piezas. Criterio para el futuro (no regla): si algo va mal desde la base, valorar rehacerlo antes que seguir parcheando.
- **Frontend y backend separados.** Así se puede cambiar el HUD sin romper el cerebro.
- **Contrato entre los dos** (`CONTRATO.md`). Es la única forma en que se hablan.
- **HUD con tecnología web** (HTML, CSS y JS) dentro de una ventana de escritorio. Es donde la IA diseña mejor y sirve para el móvil más adelante. Propuesta para la ventana: pywebview, porque el cerebro es Python. Se confirma en la tarea 1.1.
- **Una sola ventana que cambia por pasos**, en vez de paneles y pestañas.
- **Autónomo, con bandeja de aprobaciones** por proyecto, en vez de preguntar a cada paso.
- **Modelos:** Opus para planificar y decidir, Sonnet para casi todo y Haiku solo para tareas sencillas donde no pueda fallar.
- **Una sola IA a la vez:** nunca Claude junto con otra IA.
- **Toda función nueva lleva su cambio en el HUD.**
- **Herramientas, paquetes de terceros y extensiones:** se decide en cada caso; las que hagan falta, sin más.

## 2026-12-07 — Tarea 1.1: entorno y ventana

- **Ventana con pywebview (confirmado).** Funciona en Windows con el motor Edge. Arranque en `main.py` de la raíz, no en `cerebro/`, para que el cerebro no dependa de la ventana.
- **Python 3.13 en `D:\IA\herramientas\python313`**, fuera del PATH y sin ser el Python por defecto (ese sigue siendo el 3.15). Porque pywebview necesita `pythonnet` en Windows y la 3.15 es demasiado nueva para darlo por seguro. Instalado solo desde python.org. El `.venv` vive dentro de JARVIS2.
- **Python del JARVIS viejo movido a `D:\IA\herramientas\python312`**, para tener todos los Python juntos y fuera de los proyectos.
- **Sin el servidor MCP `jarvis_mcp`** del JARVIS viejo: se quitó de la configuración global de Claude Code para no mezclar los dos JARVIS.
- **Versiones fijadas en `requirements.txt`**, para que una actualización no rompa la ventana sin avisar.
- **El HUD no se conecta a internet:** las fuentes (con sus licencias OFL) van en `hud/fuentes/`. Así funciona sin conexión y no avisa a terceros al abrirse. Una prueba lo vigila.

## 2026-12-07 — Tarea 1.2: claves

- **Cifradas con DPAPI en `%LOCALAPPDATA%\JARVIS2\claves.json`**, fuera del repositorio: no depende de `.gitignore` y solo las descifra tu cuenta de Windows. Límite: cualquier programa que corra con tu cuenta podría hacerlo.
- **Sin variables de entorno:** la única entrada es Configuración, para tener un solo sitio donde buscar.
- **La clave no viaja por el contrato:** el HUD la entrega con una llamada local de pywebview que solo devuelve el estado.
- **No se enseña ni un trozo de la clave**, solo si está guardada.
- **El registro tapa el valor exacto y las formas de clave.** Por eso `main.py` descifra las claves al arrancar.
- **Al guardar se vacía el portapapeles.** El historial de Win+V no se borra, y si Windows sincroniza el portapapeles entre dispositivos la clave sale del PC al copiarla: hay que tener esa opción desactivada.
- **Claude Code tiene bloqueada la herramienta de lectura en esa carpeta** (`.claude/settings.json`). Eso no frena un script o un comando: para eso está la regla de `CLAUDE.md`. No ejecuta código que descifre claves reales. Para probar la app se usa un `LOCALAPPDATA` temporal.

## 2026-12-07 — Varias claves con nombre

- **Lista fija en `claves.PROVEEDORES`** (hoy Anthropic y Proton), no nombres libres: el HUD se dibuja solo a partir de ella y no se puede guardar nada con un nombre inventado.
- **Se aceptan contraseñas**: mínimo 8 caracteres, una sola línea, con espacios si hace falta. El registro tapa también su forma escapada.
- **Toda clave o contraseña nueva pasa por `cerebro/claves.py`**, para tener un solo sitio cifrado y un solo filtro.

## 2026-12-07 — Tarea 1.3: conexión con Claude

- **Suscripción por defecto, con `claude -p`** (como el JARVIS viejo), para no gastar API. Para uso personal, con Claude Code sin modificar y tu propia sesión, la [página legal](https://code.claude.com/docs/en/legal-and-compliance) habla de «uso individual» y no lo prohíbe; la [página de soporte](https://support.claude.com/en/articles/15036540) dice que `claude -p` gasta de tus límites. **Riesgo:** nada lo permite con esas palabras, Anthropic escribe «for now» y puede aplicar restricciones sin avisar.
- **La clave de API es opcional y está apagada.** Es la salida si lo anterior cambia. Elegirla pide confirmación y JARVIS nunca cambia a ella solo, ni al agotar el límite.
- **Antes de cada uso se exige `authMethod = claude.ai`** (`claude auth status`), para no cobrar sin querer. JARVIS no lee las credenciales de Claude Code.
- **`claude -p` va aislado:** sin tus ajustes, herramientas ni conectores MCP (`--strict-mcp-config`).
- **Una llamada a la vez**, con un candado común a las dos conexiones.
- **Sin herramientas todavía:** ninguna tarea las pide.
- **Al borrar la clave de Anthropic, o guardar la primera, se vuelve a la suscripción:** la API solo se activa eligiéndola.
- **Límite que JARVIS no controla:** si tienes activado el uso extra (créditos) en claude.ai, pasar el límite de la suscripción cobra. Para no pagar nunca, tenlo desactivado.

## 2026-12-07 — Tarea 1.4: coordinador

- **Sin cambiar el contrato:** el chat usa `mensaje`, `respuesta_chat` y `aviso` (nivel `fallo`), que ya existían. Viajan por `Api.enviar` de pywebview, que devuelve la lista de mensajes del contrato con que contesta el cerebro. En la 1.5 el cerebro podrá empujarlos con el mismo `recibir()` del HUD.
- **Historial en `%LOCALAPPDATA%\JARVIS2\historial.jsonl`**, una línea por hecho (`usuario`, `jarvis`, `herramienta`, `error`), solo se añade. Con la respuesta se guarda el gasto, para la 1.6. Todo pasa por `tapar` antes de escribirse.
- **A Claude va lo que hay en el historial, ya tapado:** si escribes una clave en el chat, no llega a la IA.
- **A Claude solo van los últimos 20 mensajes**, porque `claude -p` reenvía toda la conversación en cada llamada. El historial completo queda en disco.
- **Un mensaje cada vez** en el coordinador, para que el historial no se cruce.
- **Provisional hasta la 1.5:** el HUD cambia él mismo la etiqueta a «Pensando» mientras espera. Cuando exista `estado`, la pondrá el cerebro.

## 2026-12-07 — Tarea 1.5: contrato mínimo

- **El cerebro empuja los mensajes** con `evaluate_js("recibir(...)")` en el momento en que pasa cada cosa. Si se devolvieran todos al final, no se podría avisar de PENSANDO antes de responder. Es el mismo canal que usarán `escena`, `progreso` y `registro`.
- **`api.enviar` ya no devuelve nada.** Se retira lo provisional de la 1.4: el HUD ya no pone la etiqueta él solo. Solo si no puede hablar con el cerebro pinta él un aviso y EN ESPERA.
- **EN ESPERA va siempre al final** (en un `finally`), aunque algo falle, para que el HUD nunca se quede en PENSANDO.
- **Simulador en `pruebas/simulador.py`:** el HUD real con una conexión falsa y datos en una carpeta temporal. No usa IA ni tus claves.

## 2026-12-07 — Tarea 1.6: gasto y tope diario

- **Se cuentan mensajes y tokens, no dinero**, porque se usa la suscripción. Topes fijos en `coordinador.py`: 50 respuestas y 500.000 tokens al día; provisionales hasta ver el uso real.
- **Se suma desde el historial**, sin archivo aparte. Los tokens incluyen los de caché. El día es el de la fecha local.
- **Al llegar al tope no se llama a nadie** y nunca se cambia de conexión. Vale igual con la API.
- **Se comprueba antes de cada mensaje:** una respuesta larga puede pasarse del tope de tokens una vez.
- **Una llamada que falla no suma**, aunque haya podido gastar algo.

## 2026-12-07 — Tarea 2.1: pantalla en reposo

- **Sin barra de título de Windows** (`frameless=True`): la ventana queda limpia. Se arrastra desde la cabecera del HUD y tiene sus botones de minimizar, maximizar y cerrar, que son llamadas locales en `main.py`, fuera del contrato. **Límite:** sin bordes no hay acoplar de Windows ni se cambia el tamaño tirando del borde; solo maximizando o con Win+flechas. Se eligió así, frente a una barra nativa pintada de oscuro, para que la ventana quede limpia.
- **Se abre maximizada**, maximizándola cuando ya se ve: `maximized=True` de pywebview la deja desplazada y en parte fuera de la pantalla.
- **El estado maximizada solo lo cambian los avisos de Windows** (eventos `maximized`/`restored`), que además actualizan el icono del HUD. Invertirlo también al pulsar hacía falta varios clics: pywebview avisa desde otro hilo y los dos cambios se pisaban.
- **Arrastre propio** en vez del de pywebview, que solo mueve: arrastrar la ventana maximizada la restaura bajo el ratón, como Windows, y un clic o un doble clic sin mover no la restaura. Cada movimiento lleva la hora del evento y `main.py` descarta los que llegan tarde, porque cada llamada del HUD va en su propio hilo.
- **El cerebro es el SVG de la maqueta**, copiado por script con el color fijo. Es provisional: la 2.3 lo cambia por el 3D.
- **El cerebro se acelera con `estado` = `PENSANDO`** y se calma con cualquier otro. Sin mensajes nuevos; la 2.2 podrá usar `escena`.
- **La frase de reposo («Te escucho. Escribe abajo.») la pone el HUD** cuando llega EN ESPERA sin frase, para no tocar `cerebro/` en un cambio de aspecto.
- **El cerebro es lo único que encoge**, para que a 900×600 y con una respuesta larga la barra de chat siga dentro de la ventana.
- **Fuera de esta tarea:** pasos, autonomía, avisos flotantes, sugerencias y micrófono de la maqueta.

## 2026-12-07 — Tarea 2.2: escenas, pensamientos y registro

- **Los campos de `datos` y las opciones de los botones están en `CONTRATO.md`**, para que el cerebro y el HUD no los adivinen.
- **El HUD solo enseña lo que llega:** no mete retrasos ni inventa pasos. Guarda a la vista los 4 últimos pensamientos y las 4 últimas líneas de registro.
- **Dos columnas que encogen, sin apilarse:** cabe a 900×600 y no hace falta otra disposición. Por debajo de 1400 px los pasos bajan a una segunda línea de la cabecera.
- **Los pasos pendientes van en `#6F8596`**, no en el `#4E6676` de la maqueta, que casi no se lee.
- **El simulador sustituye al coordinador** por un guion fijo que espera a los botones. `cerebro/` y `main.py` no cambian.
- **Fuera de esta tarea:** `progreso`, `aprobaciones`, autonomía con cuenta atrás, voz y el botón «Abrir».

## 2026-12-07 — Tarea 2.3: cerebro 3D

- **WebGL 1 a mano, sin librería** (`hud/cerebro3d.js`, unas 150 líneas): three.js pesa ~600 KB para lo mismo y no se carga nada de internet.
- **Geometría fija con semilla** (300 neuronas en esfera, 120 en nube interior, 3 vecinas más cercanas y 40 líneas largas). Cada fotograma solo cambia uniforms; la profundidad y los destellos se calculan en el shader.
- **Capas de `#cerebro`:** SVG de fondo (halo, rejilla, órbitas), canvas y un SVG pequeño con el núcleo encima. Lo plano va en `<g class="plano">`, que se oculta cuando hay 3D.
- **El 3D se marca con `data-3d`, no con una clase:** `recibir()` reescribe `className` y borraría la clase.
- **Respaldo:** si WebGL falla o se pierde el contexto, se quita `data-3d` y se ve el SVG plano de siempre. Cero código de respaldo nuevo. Un contexto perdido no se recupera: queda el SVG hasta volver a abrir JARVIS.
- **calm / busy:** giro 6 °/s y 24 °/s, destellos cada 8 s y cada 1,8 s, con transición de ~1 s (`k`; ángulo y fase se integran con `dt`). Con «reducir movimiento», un fotograma fijo y sin bucle.
- **Ahorro:** DPR entre 1,5 y 2, 30 fps en calm, `requestAnimationFrame` se para solo con la ventana oculta.
- **Gasto medido** (simulador en reposo 60 s, árbol de procesos del simulador, 16 núcleos): SVG sin 3D 7,4 % de CPU; 3D a 60 fps 3,3 %; 3D con 30 fps en calm 2,6–3,1 % (dos medidas). GPU ~1,5–2,5 %. El 3D cuesta menos que el SVG animado por CSS.

## 2026-12-08 — Tarea 2.4: nuevo aspecto

- **Three.js r128 local en `hud/lib/`** (7 archivos + LICENSE, con sus SHA-256 en `hud/lib/LEEME.md`) en lugar del WebGL a mano de la 2.3: el brillo real (bloom) y las partículas por shader salen con mucho menos código propio. Se usa r128 porque sus `examples/js` son globales y cargan desde `file://` (los módulos ES no). No se carga nada de internet. **Los 7 archivos se copian tal cual:** `test_arranque.py` no mira `hud/lib/` en la búsqueda de URLs (`three.min.js` lleva el namespace `http://www.w3.org/...`, que no carga nada) y una prueba nueva comprueba que todo `<script src>` es un archivo local que existe.
- **Enganche HUD → 3D sin API:** `recibir()` pone `data-modo` (`reposo`, `pensando`, `trabajando`, `hablando`) y `data-chispa` en `#cerebro`, y `data-tarjeta` cuando hay tarjeta a la derecha; `cerebro3d.js` los lee en cada fotograma. Sin 3D no se rompe nada. Se conservan de la 2.3 el respaldo SVG (sin `THREE`, si falla `WebGLRenderer` o se pierde el contexto), reducir movimiento (fotograma fijo, con oyente de cambio), 30 fps en reposo con el `dt` sumando los fotogramas saltados, y parar con la ventana oculta.
- **«Hablando» lo pone el HUD**, no el cerebro: dura mientras entran las palabras de la `respuesta_chat` (85 ms por palabra + 0,5 s) y luego vuelve al modo del último `estado`, porque `EN ESPERA` llega justo detrás de la respuesta.
- **`TRABAJANDO` es un valor nuevo de `etiqueta`**, no un campo nuevo; el simulador lo envía al construir. El coordinador aún no lo usa (no se toca `cerebro/`).
- **Configuración se abre desde `J.A.R.V.I.S.`** (ahora un botón); el detalle (conexión, mensajes, tokens y barra de hoy) sale al pasar el ratón o con el foco y acaba en «CLIC PARA CONFIGURAR». Arrastrar desde ahí mueve la ventana (a partir de ~4 px) con el mismo código de arrastre; un clic sin mover abre el diálogo. El punto es verde o ámbar según `comprobar_conexion()`, que se llama una vez al abrir y no gasta.
- **Sin micrófono hasta la 4.1:** sería un botón muerto; en su sitio va el botón redondo de enviar. Las sugerencias son dos (fuera «Revisa mi correo», que no funciona hasta la 5.1).
- **La frase de reposo («Te escucho. Escribe abajo.») desaparece:** el HUD ya no la pone (sustituye a lo dicho en la 2.1); `frase` solo se ve si el cerebro la manda. La escena `pensar` ya no tiene tarjeta: lo cuentan la esfera y los pensamientos.
- **Las piezas de la 2.2 (pasos, tarjetas de escena y registro) quedan aparcadas en un panel fijo a la derecha, sin rediseñar,** hasta la 2.5. Los botones y `data-opcion` funcionan igual.
- **Una sola fuente, Space Grotesk;** se borran Inter y JetBrains Mono y sus OFL. El código, cuando llegue, usará Cascadia Mono o Consolas del sistema.
- **Gasto medido** (simulador en reposo, árbol de procesos del simulador, 60 muestras de GPU durante el mismo minuto, solo el motor 3D, cada versión dos veces; 16 núcleos, GTX 1660 SUPER, pantalla al 100 %): **CPU 2,1 %** (la 2.3: 2,6–3,1 %) y **GPU ~18 %** (la 2.3: ~2 %). Bajar a 6.000 partículas y 1.300 estrellas no cambia la GPU (17,9 % frente a 18,1 %): el gasto es el brillo a pantalla completa. Calcularlo a media resolución cambia mucho el aspecto (partículas como manchas). **Decisión del usuario: se deja así**, con 9.000 partículas y 2.600 estrellas como la demo. Una primera medida con 5 muestras sumando todos los motores salió muy ruidosa (8,8–20 %) y no vale para comparar.
- **Un contexto WebGL perdido no se recupera** (como en la 2.3): queda el SVG hasta volver a abrir JARVIS.
- **El escáner de claves salta un archivo de `hud/lib/` solo si su SHA-256 coincide con el de `hud/lib/LEEME.md`** (decisión del usuario): `three.min.js` da un falso positivo en su línea minificada. `.gitattributes` guarda `hud/lib/` byte a byte, porque con `autocrlf` git cambiaría los saltos de línea al clonar y los hashes dejarían de coincidir. Límite: quien cambie LEEME.md puede eximir un archivo, así que se revisa siempre en el diff.

## 2026-12-08 — Tarea 2.4b: copiar, Markdown y bandas de color

- **No se podía copiar por pywebview,** que bloquea la selección por defecto: `text_select=True`. El HUD la quita solo en la cabecera y en los botones. Ctrl+C funciona aunque los atajos del navegador estén apagados.
- **Markdown propio (`hud/markdown.js`), sin librerías:** solo negrita, cursiva, listas y código. En vez de escapar HTML, nunca se interpreta: todo entra con `textContent`, y las etiquetas y atributos son fijos del HUD. Sin enlaces. Por eso una lista numerada que empieza en otro número se deja como texto (el número iría en un atributo). Sin títulos (se quitan las `#`), tablas ni listas anidadas (salen planas).
- **La prueba de seguridad usa Edge sin ventana,** el motor de la app, con un control que demuestra que detecta una ejecución. Sin Edge se salta.
- **Bandas de color: todo el render en HalfFloat** (composer y búferes del brillo, que se cambian después de crearlos para no tocar `hud/lib/`) y un pase final con la viñeta y un ruido fijo de ±1/255. La viñeta CSS solo queda para el respaldo SVG: encima del 3D volvería a redondear a 8 bits. Los degradados CSS llevan además una capa de ruido (`.grano`).
- **En HalfFloat el brillo salía doble:** la mezcla del bloom tiene alfa ~2 y en 8 bits se recortaba a 1. Se recorta en `materialCopy`.
- **Gasto medido** (mismo método que la 2.4, dos veces cada uno): GPU 16,9 y 17,6 % antes; 17,8 y 18,2 % después.

## 2026-12-08 — Tarea 2.5: panel derecho, aprobaciones y agentes

- **Contrato con campos opcionales, sin mensajes nuevos.** `agente` en las tareas de `progreso`, `coste` en `progreso` y en los datos de `ficha` y `listo`, y `previsto_eur` en `listo`. Sin ellos el HUD tendría que inventarse los agentes y el coste. `cerebro/` no cambia: el coordinador aún no manda escenas, progreso ni aprobaciones. Los manda el simulador.
- **El panel se construye con `createElement` y `textContent`,** también los títulos que se descifran y las cifras que cuentan. Lo que no llega no se pinta. Sin `coste` no aparece el bloque.
- **«N de M mensajes» sale siempre de `gasto`,** nunca fijo. Sin `gasto`, solo «Con tu suscripción: incluido». Se repinta al llegar cada `gasto`.
- **«Aprobar todo» pide un segundo clic** (decisión del usuario). El primero cambia el botón a «¿Aprobar las N? Pulsa otra vez» en ámbar. Si en 4 s no hay segundo clic, o se pulsa Esc, vuelve sin hacer nada. Solo se aprueban las que estaban en pantalla en el primer clic, y una por una, con un `aprobar` cada una.
- **Las aprobaciones pendientes siguen a la vista al cambiar de escena,** salvo con `reposo`. El id vuelve al cerebro tal cual llegó, sea texto o número.
- **Se quedan la línea de luz de cada bloque y la fibra de los agentes** (decisión del usuario, como dicen ESTILO y la demo). Se quitan los «pasos» de la 2.2 y las tarjetas `.glass`. Las tareas no llevan línea entre los puntos.
- **El panel tiene márgenes a izquierda y derecha** para que no se corten el giro en 3D, el fundido de detrás ni las aprobadas que vuelan hacia la esfera. Si no cabe, se desplaza con la rueda (sin barra).
- **El simulador para a mitad de construir** con 3 aprobaciones y espera un `aprobar` por cada una. Un id que no conoce, o uno repetido, se ignora. «agentes» lleva directo a construir.
- **Prueba en Edge sin ventana** (`test_panel.py`, sin el 3D): texto hostil en la ficha, las tareas y las aprobaciones; el reparto del coste; ✓ y ✕; y «Aprobar todo» con un clic, con dos, con Esc y pasado el plazo. Encontró un nombre repetido (`cabecera`) que rompía todo el script del HUD.
- **Agentes sin API nueva:** el HUD pone un `<li data-agente>` por agente en `#agentes`, dentro de `#cerebro`, con nombre, tarea y barra, todo con `textContent`. `cerebro3d.js` saca una bolita de partículas por cada `<li>`, con su fibra y la chispa que viaja, y coloca la etiqueta debajo. Cuando todas las tareas del agente están hechas, o llega `listo` o `reposo`, el HUD marca el `<li>` con `data-sale`. La bolita vuelve entonces a la esfera y el `<li>` se quita al segundo. Sin 3D, las etiquetas se ven en fila bajo la esfera. La geometría de los Sprite de Three.js es compartida: al quitar un agente solo se libera la suya propia.
- **Los puntos del panel laten 3 veces al llegar y se quedan fijos** (decisión del usuario): latir sin parar gastaba ~1 punto de CPU. La inclinación 3D del panel casi no gasta (0,15 puntos).
- **Gasto medido**, con un método nuevo: simulador con su árbol de procesos, 25 s de espera, 60 s de CPU y 60 muestras de GPU del motor 3D sumando los procesos del árbol, dos veces cada caso alternando. Script en el scratchpad, no en el repo. Con este método el reposo da **3,0–3,1 %** de CPU y 7,5 % de GPU, igual en 2853c83 (2.4b) que ahora. El panel oculto no gasta nada. El 2,1 % de la 2.4 salía de otro script y no se puede comparar.
  - **Parado en aprobaciones, sin el código de los agentes y con el latido continuo:** 5,4–5,5 % de CPU y 14–19 % de GPU.
  - **Parado en aprobaciones, con 1 agente y el latido corto:** 4,0–4,2 % de CPU y 10,8–11,4 % de GPU.
  - **Corrección:** estas dos líneas se apuntaron como «construir con 3 agentes» y era falso. El simulador se para en las aprobaciones con un solo agente (Revisor) y en `EN ESPERA`, o sea, con la esfera a 30 fps. La medida buena, con 3 agentes, está en «Fluidez».
  - **El tope de 3,5 % del plan salía de la escala vieja.** Decisión del usuario: se acepta, y el tope pasa a ser reposo +1,5 puntos con este método.

## 2026-12-08 — Fluidez: tope de fps según la pantalla

- **La poca fluidez era el tope de 30 fps en reposo,** que incluía ficha y aprobaciones: 28 fps reales y a saltos de 36–53 ms. Medido en la ventana real: ni los desenfoques, ni las etiquetas de los agentes, ni las animaciones, ni el panel entero cambiaban los fps. Fuera de reposo no había tope y se pintaba a 280.
- **Un solo tope para todas las escenas: el divisor exacto del refresco de la pantalla que no pase de 75 fps** (280 Hz → 70, 240 → 60, 165 → 55, 144 → 72, 60 → 60). Sustituye al «30 fps en reposo» de la 2.3 y la 2.4. Decisión del usuario: antes se probó con 150 como máximo (140 fps) y la GPU dio 27–38 %.
- **El refresco se calcula en `cerebro3d.js`** con los intervalos de `requestAnimationFrame`, sin llamadas a Python, y se recalcula solo al cambiar de monitor (esto último sin probar).
- **Se decide por tiempo, no contando refrescos:** contando, un fotograma lento hacía perder un refresco y salían ~93 fps en vez de 140.
- **Gasto medido** a 70 fps (ventana real 1920×1080, GTX 1660 SUPER, método de la 2.5, con 3 agentes en construir y aprobaciones). CPU / GPU: reposo 3,0 % / 15 %, ficha 5,1 % / 18 %, construir 4,3 % / 18 %, aprobaciones 4,8 % / 19 %. Antes: 2,5 / 8, 4,2 / 12, 6,8 / 28 y 3,9 / 14. Se midió con un tope temporal de 70 fps; con el código final se comprobaron los fps (70 exactos en las cuatro).
- **El % de GPU de Windows baila entre sesiones** (depende de la velocidad a la que vaya la tarjeta) y cae casi a 0 si la ventana queda tapada: solo vale comparar medidas seguidas y sin tocar el PC.
- **El tirón de la primera escena se queda** (decisión del usuario). La primera escena de cada sesión da un parón de 200–300 ms; las siguientes van bien (4–54 ms). Sin el desenfoque de entrada baja a ~100 ms (una medida), pero el aspecto aprobado no se toca. Se probó, sin éxito suficiente, a pintar antes algo casi invisible:
  - La ficha entera oculta (22–114 ms, irregular), un bloque con el giro 3D (243–268 ms, no sirve) y solo cargar las fuentes (no sirve).
  - Un bloque suelto con el desenfoque funcionaba inyectado desde fuera a los 4 s o más (8 de 9), pero con el código dentro del HUD solo 4 de 8 (39–89 ms frente a 196–200). Antes de 4 s falla a menudo. No se sabe por qué: si se retoma, empezar por registrar en la página cuándo se pinta.


## 2026-12-08 — 2.5b: esfera sin filamentos

- **Fuera los filamentos hacia el centro** (decisión del usuario): se veían como estelas de meteorito. La demo aún los tiene; en la esfera manda ESTILO.
- **El interior se rellena:** 10.000 puntos en total, la corteza igual (6.120) y 3.880 dentro, repartidos, más finos y tenues, con deriva suave en el shader.
- **La señal de actividad pasa a destellos de puntos interiores,** con los mismos valores de `STATES` y `data-chispa` que movían las chispas. Las fibras de los agentes se quedan.
- **Sin medir CPU/GPU** (decisión del usuario): cambio pequeño. Si se notan tirones, medir con el método de la 2.5.

## 2026-12-12 — Tarea 2.6: modo contenido

- **`cerebro/` no cambia.** El coordinador aún no manda escenas ni vistas: las manda el simulador (`carpetas` y `código`), igual que en la 2.2 y la 2.5. El contrato lo fijó e59c3da.
- **Cada `vista` lleva el estado completo,** no solo lo nuevo. El HUD compara con lo que ya pintó: del código solo escribe las líneas nuevas y de las carpetas solo lanza chispas por los archivos que suben.
- **El usuario manda sobre la vista abierta:** si pulsa un botón de vista, las órdenes del cerebro no se la quitan mientras pida esa misma vista; y tras ✕ no se reabre hasta que el cerebro pida otra distinta. Cualquier `escena` o `aprobaciones` cierra el escenario para que se vean.
- **Topes:** 40 carpetas dibujadas (el resto se cuenta con «Y N CARPETAS MÁS»), 30 chispas a la vez y 80 puntos de origen como mucho.
- **Esfera en la esquina:** dibuja 4.000 partículas de las 10.000 (la corteza va repartida, así que la esfera sigue entera), con puntos al 70 % y menos brillo.
- **El texto del cerebro entra siempre como texto:** `textContent` o `append` de cadenas. El código pasa por `Markdown.colorear`, que crea spans con `textContent`. No hay `innerHTML` en `vistas.js`; el único del HUD es una cadena fija. `test_vista.py` lo comprueba con un nombre hostil.
- **Gasto medido** (método de la 2.5: simulador con su árbol de procesos, 25 s de espera, 60 s de CPU y 60 muestras de GPU, 2 tandas alternas, 16 núcleos, 9 procesos). Con la vista de carpetas abierta y la esfera en la esquina:

  | Caso | CPU | GPU | Esfera |
  |---|---|---|---|
  | Reposo | 3,31 % y 3,02 % | 16,1 % y 16,6 % | 70 fps |
  | Esquina con carpetas | 3,39 % y 3,10 % | 15,1 % y 14,8 % | 70 fps |

  La esquina cuesta lo mismo que el reposo (dentro del ruido) y no baja la fluidez: 70 fps, el tope de esta pantalla. Los fps se cuentan como dibujos de la esfera por segundo, con un contador inyectado en `drawArrays`. La vista estaba quieta (sin chispas); mientras suben archivos habrá algo más. La GPU de esta tanda es más alta que la de la 2.5 (7,5 %), pero ahora sube también en reposo y ya se dijo que baila entre sesiones.

## 2026-12-12 — Fundido de entrada del HUD

- **El HUD se esconde hasta que la esfera ha arrancado** (`data-listo`, con fundido de 0,5 s), porque antes se veía un instante el dibujo plano de repuesto (SVG) y luego saltaba a la esfera 3D; si `data-listo` no está a los 3 s, se muestra igualmente para no quedar nunca en negro. Sin WebGL sigue valiendo el dibujo plano.

## 2026-12-12 — Tarea 2.7: simulador completo

- **Contrato, `cerebro/` y HUD sin cambios.** Solo se usan `vista` y `aviso`, que ya existían (`aviso` admite `info`, `hecho` y `fallo`; el HUD lo pinta con `textContent`).
- **Las vistas van dentro del encargo:** `codigo` se escribe al crear el equipo (antes de las aprobaciones, que la cierran) y `carpetas` se ordenan al aprobar lo último (antes de `listo`, que la cierra). Los atajos «carpetas», «código», «agentes» y «formato» se quedan.
- **`aviso` `hecho` al terminar y «fallo» para ver el error.** «fallo» solo salta si el mensaje es exactamente esa palabra; «arregla el fallo de…» es un encargo normal (lo comprueba una prueba).

- **El panel no se inclina con el ratón sobre sus botones** (2.7): al inclinarse mientras el cursor estaba encima, el botón se escapaba del ratón y el hover parpadeaba. Sobre un botón queda quieto; en el resto del panel sigue la inclinación.

- **Ficha real, una sola llamada** (3.1): el Coordinador contesta en la misma llamada con texto (charla) o con un bloque `<ficha>{json}</ficha>`. Una llamada aparte para clasificar costaría el doble. Si el JSON no vale, se muestra como charla. Contrato sin mensajes nuevos.
- **El coste de la ficha lo calcula el código, no la IA** (3.1): la IA solo elige `pequeno`, `medio` o `grande`; `cerebro/precios.json` guarda los precios (Anthropic, platform.claude.com/docs/en/about-claude/pricing, 12-12-2026, sin caché), los tokens de cada tamaño y `eur_por_usd`. `eur_por_usd` (0,92) y los tokens por tamaño son aproximados, a ojo, hasta ver el uso real (el usuario lo aceptó así).
- **«Aprobar ficha» aún no construye** (3.1): se anota («herramienta» en el historial, que no va a Claude), se registra y avisa «Ficha aprobada; aún no sé construirla». El equipo llega en la 3.3.
- **Texto de la ficha sin tocar, pintado con `textContent`** (3.1): el cerebro no filtra HTML y el HUD nunca lo interpreta. Lo prueba `test_panel.py` con `<b>x</b>`.
- **Una ficha nueva vacía el registro del panel** (3.1): si no, el «Ficha aprobada» de la anterior quedaba debajo de la nueva y parecía aprobada. El `registro` «Ficha preparada» llega después de la escena, así que sobrevive. Cambio solo del HUD.

## 2026-12-12 — Tarea 3.2: bandeja de aprobaciones

- **Los permisos salen de la misma llamada que la ficha** (`proyecto` y `permisos` dentro de `<ficha>`): una segunda llamada gastaría más. Entran en la bandeja al aprobar la ficha.
- **Sin campos nuevos en el contrato:** `aprobaciones` (`proyecto`, `id`, `que`, `por_que`, `coste`) y `aprobar` (`id`, `si`) ya estaban. `coste` va vacío.
- **Se guarda en `%LOCALAPPDATA%\JARVIS2\bandeja.json`,** tapado antes de escribir y con escritura atómica. Si el archivo se estropea, JARVIS falla en vez de pisarlo.
- **Un proyecto cada vez, el más antiguo.** El HUD enseña su nombre y espera 1 s antes de poner el siguiente, para que un doble clic no decida un permiso de otro proyecto.
- **Aprobar aún no ejecuta nada:** llega con la 3.3 y la 3.4.
- **La última ficha sin aprobar se guarda en `ficha.json`** y se vuelve a enseñar al abrir: al usarlo, cerrar antes de aprobar la perdía junto con sus permisos, y Claude seguía creyéndola en pantalla. Sustituye a la anterior si llega otra.

## 2026-12-12 — Tarea 3.3: fábrica de agentes

- **El sí a crear agentes va en la pantalla de equipo,** no en la bandeja (decisión del usuario): ya estaba en el contrato y en el HUD, y se ven juntos nombre y función antes de decidir. Lo demás (gastar, enviar, publicar, borrar) sigue en la bandeja.
- **Los agentes creados van a `agentes/creados/`, fuera de git:** los escribe la IA a partir de lo que pide el usuario y no deben acabar en GitHub.
- **Quedan en `estado: borrador` y nada los lee** (solo su nombre, para no proponerlos otra vez). Antes de ponerlos a trabajar (3.4) el usuario verá y aprobará sus instrucciones.
- **Lo decidido va al final de las instrucciones de Claude** (las 10 últimas líneas de aprobado, rechazado y agentes, y los nombres que ya existen): sin llamadas extra y con pocos tokens.
- **La propuesta sale de la misma llamada que la ficha** (`agentes` dentro de `<ficha>`). El nombre se limpia, no se pisa ningún archivo, y el modelo solo puede ser haiku, sonnet u opus.

## 2026-12-12 — Orden interno antes de la 3.4

- **Un archivo, un trabajo.** `hud/index.html` y `cerebro/coordinador.py` crecían con cada tarea; se parten antes de la 3.4, moviendo el código sin reescribirlo. Ni el contrato ni el aspecto cambian.
- **En el cerebro:** el coordinador reparte los mensajes y habla con Claude; `botones.py` es lo que pasa al pulsar en el HUD, `ficha.py` lee la respuesta y `historial.py` la guarda.
- **En el HUD, archivos sueltos sin módulos ni paso de compilación:** comparten nombres como antes. El orden de `<link>` y `<script>` en `index.html` importa (cascada y dependencias) y `test_arranque.py` exige la lista exacta: al añadir un archivo, se apunta allí.

## 2026-12-12 — Tarea 3.4: los agentes trabajan

- **Claude va sin herramientas** (decisión del usuario): devuelve texto y JARVIS escribe los archivos en `proyectos/`, fuera de git. En Windows, Claude Code no puede aislar comandos y un script podría leer las claves. Ejecutar queda para la 3.5, en WSL2.
- **5 llamadas como mucho por encargo:** una reparte y hasta cuatro pasos, todas contando en el tope diario.
- **Las instrucciones se aprueban en la pantalla de equipo,** que ya existía: «Crear y aprobar». Con «Ahora no» trabaja el coordinador. Las reglas comunes están en `agentes/comun/reglas.md`.
- **El coste real** suma las llamadas del trabajo (no la de la ficha) con `precios.json`; la caché, aproximada.
- **Se quita «Pedir cambios»** de `listo` hasta que haga algo.
- **Si se cierra la ventana a mitad,** el encargo no se reanuda; lo escrito se queda en su carpeta.

## 2026-12-12 — Tarea 3.5: probar en Linux lo que escriben los agentes

- **Se prueba solo y se corrige** (decisión del usuario), dos veces como mucho: hasta 7 llamadas por encargo, dentro del tope diario.
- **Distribución propia `jarvis` en WSL2,** aparte de la de Docker: sin discos ni programas de Windows, usuario sin `sudo`, sin red, 30 s y topes de memoria y disco. `dentro.py` viaja en cada ejecución: no hay copia instalada que se quede vieja.
- **`unshare --net` no basta:** el canal de WSL con Windows (`AF_VSOCK`) se corta con un filtro seccomp.
- **Las librerías se bajan antes,** solo paquetes compilados y por nombre: nada se ejecuta al instalarlas.
- **Las webs no se prueban todavía** (tarea 3.6).
- **El supervisor contesta dudas de diseño cuando el usuario no está** (decisión del usuario); gastar, publicar, borrar y commit siguen siendo solo del usuario.

## 2026-12-13 — Tarea 3.6: probar las webs

- **Chromium dentro del mismo encierro** (204 MB de descarga, unos 742 MB en disco), sin red. Va con `--no-sandbox` porque el encierro es el de fuera, y sin el tope de memoria virtual, que no aguanta.
- **Solo se detectan los errores de JavaScript al cargar.** Cómo se ve lo juzga el usuario, y la frase de `listo` lo dice.
- **Las webs que escriben los agentes no cargan nada de internet.**
