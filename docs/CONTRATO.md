# Contrato entre el cerebro y el HUD

El cerebro y el HUD solo se hablan con estos mensajes, en JSON: `{"tipo": "...", ...datos}`. Un mensaje nuevo o un cambio aquí necesita una tarea en `PLAN.md`, y se hace en este orden: contrato → cerebro → HUD → pruebas.

## Del cerebro al HUD

| tipo | datos | ejemplo |
|---|---|---|
| `estado` | `etiqueta`, `frase` | `{"tipo":"estado","etiqueta":"PENSANDO","frase":"Analizando lo que me pides"}` |
| `pensamiento` | `texto` | `{"tipo":"pensamiento","texto":"No me has dicho para quién: supongo que para ti."}` |
| `respuesta_chat` | `texto` | `{"tipo":"respuesta_chat","texto":"Anoche no había nada pendiente."}` |
| `escena` | `nombre` (`reposo`, `pensar`, `ficha`, `equipo`, `construir`, `listo`), `datos` | `{"tipo":"escena","nombre":"ficha","datos":{"entendido":"...","supuesto":"...","ideas":"...","no_hare":"..."}}` |
| `progreso` | `tareas` (`nombre`, `estado`: `pendiente`, `en_curso`, `hecho`, y opcional `agente`), `porcentaje`, `coste` (opcional, lo gastado hasta ahora) | `{"tipo":"progreso","porcentaje":50,"tareas":[{"nombre":"Montar la estructura","estado":"en_curso","agente":"Programador"}],"coste":{"eur":0.21,"tokens":60000}}` |
| `registro` | `hora`, `texto` | `{"tipo":"registro","hora":"16:02","texto":"Ficha aprobada"}` |
| `aprobaciones` | `proyecto`, `items` (`id`, `que`, `por_que`, `coste`) | `{"tipo":"aprobaciones","proyecto":"...","items":[{"id":"a1","que":"Publicar la web","por_que":"Para que se vea desde fuera","coste":null}]}` |
| `aviso` | `texto`, `nivel` (`info`, `hecho`, `fallo`) | `{"tipo":"aviso","texto":"Tu programa está listo","nivel":"hecho"}` |
| `gasto` | `mensajes`, `tokens`, `tope_mensajes`, `tope_tokens` (de hoy) | `{"tipo":"gasto","mensajes":12,"tokens":48000,"tope_mensajes":50,"tope_tokens":500000}` |
| `vista` | `nombre` (`carpetas`, `codigo`, `ninguna`), `titulo`, `por_que`, `datos` (ver abajo) | `{"tipo":"vista","nombre":"carpetas","titulo":"Tus fotos, ordenándose","por_que":"el Revisor está copiando las fotos.","datos":{...}}` |

## Del HUD al cerebro

| tipo | datos | ejemplo |
|---|---|---|
| `mensaje` | `texto`, `por_voz` | `{"tipo":"mensaje","texto":"Quiero hacer un programa","por_voz":false}` |
| `respuesta` | `a` (lo que se responde, p. ej. `ficha`), `opcion`, `texto` | `{"tipo":"respuesta","a":"ficha","opcion":"vale"}` |
| `aprobar` | `id`, `si` | `{"tipo":"aprobar","id":"a1","si":true}` |

### `datos` de cada `escena`

Todos son texto salvo los indicados. Todos son opcionales: lo que no llega no se pinta.

| `nombre` | campos de `datos` | botones del HUD (`respuesta` con `a` = nombre de la escena) |
|---|---|---|
| `reposo` | ninguno | — |
| `pensar` | `peticion` (si falta, el HUD enseña lo último que escribió el usuario) | — |
| `ficha` | `entendido`, `supuesto`, `ideas`, `no_hare`, `coste` (estimado) | `vale`, `cambiar` (el cambio se escribe después como `mensaje`) |
| `equipo` | `texto`, `agentes` (lista de `nombre`, `para`, `modelo`, `instrucciones`), `reglas`, `pregunta` (sí/no: solo con sí hay botones) | `crear`, `no` |
| `construir` | ninguno | — |
| `listo` | `titulo`, `texto`, `prueba`, `salida`, `coste` (real), `previsto_eur` (número) | `nuevo` |

### `vista` (modo contenido)

Abre el escenario y lleva la esfera a la esquina. `nombre` = `ninguna` vuelve a la esfera. `titulo` y `por_que` son texto; el HUD pone delante de `por_que` «He cambiado aquí solo:». Cada mensaje lleva el estado completo de la vista, no solo lo nuevo. Todos los campos son opcionales.

| `nombre` | campos de `datos` |
|---|---|
| `carpetas` | `origen` (`nombre`, `archivos`: número), `carpetas` (lista de `ruta`, p. ej. `ordenadas/2023/05`, y `archivos`: número), `agente` (`nombre`, `en`: una `ruta` u `origen`) |
| `codigo` | `bloques` (lista de `nombre`, `estado`: `pendiente`, `en_curso`, `hecho`, `nota` y `lineas`: lista de texto) |

Si una carpeta llega con más `archivos` que antes, el HUD los hace viajar desde el origen (como mucho unas decenas de chispas). Del código solo se escriben las líneas nuevas. Cualquier `escena` o `aprobaciones` cierra el escenario; `reposo` además olvida las vistas abiertas. Cerrar con ✕ o cambiar de vista con sus botones no envía nada al cerebro.

### `coste` (si fuera por API)

Objeto opcional: `{"eur":0.46,"tokens":120000,"partes":[{"modelo":"opus","para":"planifica","eur":0.21}]}`. `eur` y `tokens` son números; `partes` es opcional. `eur` es lo que costaría por API, también si se usa la suscripción (el HUD añade «Con tu suscripción: incluido»). `previsto_eur` de `listo` es el `eur` que se estimó en la ficha. Sin `coste` el HUD no pinta el bloque. Los mensajes de hoy («N de M») salen siempre de `gasto`, nunca de aquí.

La `ficha` real la manda el Coordinador (3.1) cuando el usuario pide un encargo. Su `coste` lo calcula el cerebro con `cerebro/precios.json`; si no hay tamaño válido, la ficha sale sin `coste`. Cada `ficha` nueva vacía el registro del panel. «Aprobar ficha» (`respuesta` `ficha`/`vale`) se anota, avisa y mete en la bandeja los permisos del proyecto; `cambiar` espera el siguiente `mensaje`. El nombre del proyecto y los permisos no viajan en los `datos` de la ficha: el cerebro los guarda y salen en `aprobaciones`. Mientras la última ficha siga sin aprobar, el cerebro la vuelve a mandar (`escena` `ficha`, con los mismos `datos`) al abrir la ventana, antes de las `aprobaciones`; deja de hacerlo al aprobarla, y una ficha nueva la sustituye.

`equipo` la manda el Coordinador (3.3) al aprobar una ficha que propone agentes, con `pregunta` en sí. Cada agente lleva sus `instrucciones` tal como se guardan y `reglas` son las comunes a todos: el usuario las ve antes de decidir. `crear` es aprobarlas: escribe los agentes y empieza el trabajo con ellos; `no` no escribe nada y empieza el trabajo sin ellos. Mientras no se decida, el cerebro la vuelve a mandar al abrir la ventana (si no hay una ficha sin aprobar); una ficha nueva la descarta. Crear agentes se pide solo aquí, nunca en `aprobaciones`.

`aprobaciones` lleva los pendientes de un solo proyecto, el más antiguo. Se envía al aprobar una ficha con permisos, al abrir la ventana si queda algo pendiente y al decidir el último pendiente de un proyecto, si hay otro. El HUD enseña `proyecto` y, si aún se está yendo el anterior, espera un segundo para que un doble clic no decida el siguiente. El `id` de cada item es único y vuelve tal cual en `aprobar`; uno desconocido o ya decidido se ignora.

Con `agente` en las tareas de `progreso`, el HUD saca de la esfera una bolita por agente: su tarea es la que está `en_curso` y su avance, (hechas + ½ en curso) / total. Vuelve a la esfera cuando todas sus tareas están `hecho` o llega `listo`.

El trabajo (3.4) empieza al aprobar una ficha sin agentes, o al decidir el equipo: `escena` `construir`, `progreso` en cada paso y `escena` `listo` con `aviso` (`hecho`, o `fallo` si se quedó a medias). `listo`/`nuevo` devuelve `escena` `reposo`. Si entrega un programa en Python (3.5) o una web (3.6), antes de `listo` lo prueba en Linux y, si falla, lo corrige dos veces como mucho: en `progreso` salen como tareas «Probarlo» y «Corregir». `listo` lleva entonces `prueba` (el resultado, en una frase) y `salida` (lo que escribió el programa, ya tapado; el HUD la pinta solo como texto). El coste previsto no cuenta las correcciones. Mientras trabaja se puede escribir: se contesta entre paso y paso.

Etiquetas de `estado` en uso: `PENSANDO` (mientras atiende un mensaje), `TRABAJANDO` (mientras construye) y `EN ESPERA` (al terminar, también si falla). El HUD mueve la esfera según la etiqueta: `PENSANDO` y `TRABAJANDO` tienen su movimiento y cualquier otra la deja en reposo; mientras llega una `respuesta_chat` la esfera «habla» un momento por su cuenta.

`gasto` se envía al abrir la ventana y tras atender cada mensaje, antes de `EN ESPERA`.

## Cómo viajan

- Cerebro → HUD: el cerebro llama a `recibir(mensaje)` del HUD con `evaluate_js` de pywebview, en el momento en que pasa cada cosa.
- HUD → cerebro: el HUD llama a `api.enviar(mensaje)`. No devuelve nada: lo que contesta el cerebro llega por `recibir`.

## Excepción: canal de claves

`lista_claves`, `guardar_clave`, `conexion`, `elegir_proveedor` y `comprobar_conexion` (en `main.py`) son llamadas locales de pywebview fuera de este contrato, porque las claves no viajan en mensajes. La clave solo va del HUD a Python; de vuelta solo llegan estados (`guardada`, `falta`, `listo`…), nunca la clave.

Igual que esas, `minimizar`, `alternar_maximizar`, `cerrar`, `mover` y `restaurar_bajo_raton` son llamadas locales de la ventana sin barra de título, y `main.py` llama a `ventanaMaximizada(si)` del HUD cuando Windows maximiza o restaura. Solo llevan posiciones y ese sí o no, y no pasan por el cerebro.

## Reglas

- Ningún mensaje lleva claves, tokens de acceso ni contraseñas (los `tokens` de `gasto` y `coste` son cantidades).
- El HUD no decide nada: muestra lo que manda el cerebro y devuelve lo que hace el usuario.
- El simulador de `pruebas/` envía estos mismos mensajes para probar el HUD sin gastar IA.
