# JARVIS 2

JARVIS es mi equipo personal: un coordinador con ayudantes especializados que me ayuda a ordenar mis ideas e información y a convertirlas en proyectos reales. Todo en una sola ventana que cambia según el paso en el que estamos.

Antes de nada lee `docs/PLAN.md`. Para el porqué de las cosas, `docs/DECISIONES.md`. Para el HUD, `docs/diseno/ESTILO.md` y `docs/CONTRATO.md`.

## Cómo trabajar

- Una tarea del plan por sesión. Al acabar: pruebas, commit en español y marcar la casilla en `docs/PLAN.md`.
- Para cambios grandes, primero un plan corto y luego por pasos.
- Respuestas cortas. Explica más solo cuando haga falta o te lo pida.
- Si algo va mal desde la base, dilo y valora rehacerlo en vez de seguir parcheando. No es obligatorio: decide con criterio.
- Apunta en `docs/DECISIONES.md` cualquier decisión nueva, con su porqué.

## Reglas obligatorias

1. **Claves.** Ninguna clave, token o contraseña sale de este PC por ningún camino: ni a git, ni a GitHub, ni a registros, mensajes, pruebas, documentos o la IA. No se leen ni se muestran. El usuario las pega en Configuración; se guardan cifradas. Toda clave o contraseña nueva se guarda con cerebro/claves.py, nunca de otra forma. Nunca se ejecuta código que descifre claves, salvo las pruebas con claves falsas.
2. **Una sola IA a la vez.** Nunca usar Claude al mismo tiempo que otra IA (Ollama, OpenAI…).
3. **Gasto mínimo** (API o suscripción, da igual): Opus para planificar y decidir, Sonnet para casi todo, Haiku solo para tareas sencillas donde no pueda fallar. Nada de bucles sin tope.
4. **HUD.** Toda función nueva llega con su cambio en el HUD: si no se ve, no está terminada. El HUD sigue `docs/diseno/ESTILO.md`.
5. **Contrato.** El cerebro y el HUD solo se hablan con los mensajes de `docs/CONTRATO.md`. Un cambio solo de aspecto no toca `cerebro/`. El contrato no se cambia sin una tarea del plan que lo diga.
6. **Permisos.** Nada que cueste dinero, se envíe, se publique o se borre sin aprobación del usuario (va a la bandeja de aprobaciones).
7. `git push` solo cuando el usuario lo pida.
8. **Supervisor.** Antes de enseñar un plan y antes de dar el informe final, pásalo al ayudante `supervisor`, corrige lo que diga y añade al final una línea «Supervisor: OK» o «Supervisor corrigió: …».

## Mapa

| Carpeta | Qué hay |
|---|---|
| `cerebro/` | Backend: Coordinador, memoria, agentes, conexión con Claude |
| `hud/` | Frontend: la ventana que ve el usuario |
| `agentes/` | Un archivo por agente de JARVIS |
| `pruebas/` | Pruebas y el simulador del cerebro |
| `docs/` | Visión, plan, decisiones, contrato y diseño |
| `.claude/agents/` | Ayudantes para construir JARVIS: diseñador, programador y revisor (si aún están en `ayudantes/`, muévelos aquí) |
