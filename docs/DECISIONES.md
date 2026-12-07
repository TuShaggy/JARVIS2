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
