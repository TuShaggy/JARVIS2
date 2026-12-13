# Plan

Una fase no empieza hasta que la anterior funciona y el usuario la ha usado. Una tarea por sesión.

## Fase 0 — Diseño ✅

- [x] Maqueta del HUD de una sola ventana (`docs/diseno/maqueta/`)
- [x] Estilo, contrato y decisiones escritos

## Fase 1 — El cerebro responde

Objetivo: hablar con JARVIS en una ventana sencilla y que conteste bien.

- [x] 1.1 Estructura del proyecto: entorno de Python, `cerebro/` y `hud/` vacíos que arrancan, ventana de escritorio (ver DECISIONES: pywebview) y pruebas que pasan.
- [x] 1.2 Claves: traer el guardado cifrado del JARVIS viejo (`PIEZAS_REUTILIZABLES.md`) y una pantalla mínima para pegarlas. Prueba de que ninguna clave aparece en registros.
- [x] 1.3 Conexión con Claude: reutilizar la del JARVIS viejo, comprobando que cumple las condiciones de uso de Anthropic. Un solo proveedor activo a la vez.
- [x] 1.4 Coordinador: responde por la barra de chat con Sonnet. Historial completo guardado, también lo que hacen las herramientas.
- [x] 1.5 Contrato mínimo: el cerebro envía `estado` y `respuesta_chat`; el HUD los muestra. Simulador en `pruebas/`. Anotar en `CONTRATO.md` la excepción del canal de claves (`lista_claves`, `guardar_clave`, `conexion`, `elegir_proveedor` y `comprobar_conexion` en `main.py`, llamadas locales de pywebview que solo devuelven estados).
- [x] 1.6 Registro de gasto por mensaje y tope diario (mensajes y tokens). Mensaje `gasto` en el contrato.

## Fase 2 — El HUD de la maqueta

- [x] 2.1 Reposo: cerebro en grande y barra de chat, según `ESTILO.md`.
- [x] 2.2 Escenas que cambian con `escena`, y el «qué está haciendo» con `estado`, `pensamiento` y `registro`. Fijar en `CONTRATO.md` los campos de `datos` de cada escena y las opciones de sus botones; el simulador envía estos mensajes y espera a los botones.
- [x] 2.3 Cerebro 3D real (WebGL), que se acelera cuando piensa.
- [x] 2.4 Nuevo aspecto según `docs/diseno/demo-v2.html` y `ESTILO.md`: esfera de partículas con brillo (Three.js copiado en `hud/lib/`), estrellas que viajan, cabecera mínima, chat abajo a la izquierda y una sola fuente.
- [x] 2.4b Arreglos de la prueba real de la 2.4: seleccionar y copiar texto, Markdown seguro en las respuestas (código plegado con Ver y Copiar) y sin bandas de color alrededor del halo.
- [x] 2.5 Panel derecho dinámico y agentes que brotan de la esfera (ficha, construyendo, aprobaciones, listo), movidos por mensajes del contrato. Incluye el coste si fuera por API.
- [x] 2.5b Esfera sin filamentos hacia el centro y con el interior relleno de puntos que derivan.
- [x] 2.6 Modo contenido: la esfera a la esquina y escenario con las vistas de carpetas y código. El cerebro elige la vista con un mensaje `vista` del contrato. (El correo se conecta en 5.1, con este mismo diseño.)
- [x] 2.7 Simulador completo: reproduce un encargo de principio a fin sin gastar IA, pasando por todas las escenas y vistas.

## Fase 3 — Trabajar en proyectos

- [x] 3.1 Ficha antes de empezar, con coste estimado si fuera por API (precios en un archivo de configuración).
- [x] 3.2 Bandeja de aprobaciones por proyecto.
- [x] 3.3 Fábrica de agentes: propone y crea agentes en `agentes/`. Primero: que Claude reciba lo que el usuario aprobó o rechazó (hoy no lo sabe y puede volver a pedirlo). Cambia el texto del contrato, sin mensajes nuevos.
- [x] Orden interno (antes de la 3.4): partir `hud/index.html` y `cerebro/coordinador.py` en archivos de un solo trabajo, sin cambiar lo que hace JARVIS.
- [x] 3.4 Progreso y aviso al terminar, con el coste real si fuera por API frente al previsto. Antes de poner a trabajar a un agente creado, el usuario ve y aprueba sus instrucciones.
- [x] 3.5 Ejecutar lo que escriben los agentes dentro de Linux (WSL2), sin acceso a los discos de Windows, comprobado con claves falsas. Se prueba solo y se corrige (dos veces como mucho); `listo` gana el resultado y la salida en el contrato. Diseño: `docs/superpowers/specs/2026-12-12-ejecutar-en-wsl2-design.md`.
- [x] 3.6 Probar las webs: un navegador sin ventana dentro de Linux carga la página y recoge sus errores.

## Fase 4 — Voz y memoria

- [ ] 4.1 Dictado y voz (traer del JARVIS viejo).
- [ ] 4.2 Memoria y Secretario: guardar y ordenar ideas e información.

## Fase 5 — Conexiones

Cada conexión llega como agente o función, con su cambio en el HUD y su clave en `cerebro/claves.py`. No se copian claves del JARVIS viejo: se vuelven a pegar en Configuración.

- [ ] 5.1 Correo Proton (Bridge).
- [ ] 5.2 Calendario Proton.
- [ ] 5.3 GitHub.
- [ ] 5.4 Búsqueda web.
- [ ] 5.5 Voz en la nube.

## Ideas para más adelante

- Lista de encargos hechos con su coste real, para afinar la estimación de la ficha (tokens por tamaño y `eur_por_usd` de `cerebro/precios.json`).
- Perfiles de usuario: inicio de sesión en JARVIS y, en cada perfil, sus conexiones y claves cifradas (pensado para comercializarlo; cada usuario con su propia clave de API).
- En Configuración, para Proton, poner "contraseña de Bridge" en vez de "clave".
- Mostrar páginas web en el HUD con animación.
- Reproducir vídeos en el HUD.
- Modo escritorio: la bola de JARVIS flotando sobre el escritorio cuando no está en grande (para jugar o navegar).
- Aprobaciones sin interrumpir: que aparezcan sin cortar lo que se está viendo, avisar solo si todo queda parado, agrupar las parecidas y reglas «siempre permitir» definidas por el usuario.
