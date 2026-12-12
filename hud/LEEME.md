# HUD

Frontend: la ventana que ve el usuario. Sigue docs/diseno/ESTILO.md y solo usa los mensajes de docs/CONTRATO.md.

`index.html` solo tiene el HTML y enlaza el resto **en orden** (si añades un archivo, apúntalo también en `pruebas/test_arranque.py`).

| Archivo | Trabajo |
|---|---|
| `base.css` | Fuentes, colores, esfera, cabecera y estado |
| `chat.css` · `chat.js` | El chat; `chat.js` reparte además cada mensaje del cerebro (`recibir`) |
| `panel.css` · `panel.js` | Panel derecho: escenas, progreso y agentes |
| `aprobaciones.js` | Bandeja: ✓ / ✕ y «Aprobar todo» |
| `escenario.css` · `vistas.js` | Vistas grandes de código y carpetas |
| `configuracion.css` · `configuracion.js` | Ventana de Configuración: claves y conexión |
| `movimiento.css` · `fotogramas.css` | Animaciones y «reducir movimiento» |
| `comun.js` | `$` y el grano del fondo |
| `ventana.js` | Minimizar, maximizar, cerrar y arrastrar |
| `markdown.js` · `cerebro3d.js` · `lib/` | Markdown de las respuestas, la esfera 3D y Three.js |
