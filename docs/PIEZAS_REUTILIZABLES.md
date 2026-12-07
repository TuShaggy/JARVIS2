# Piezas reutilizables del JARVIS anterior

Están en `D:\IA\JARVIS`. Solo se copia lo que pida una tarea del plan, se revisa y se adapta. Nunca se copian `data/`, `.env` ni archivos de claves.

| Pieza | Ruta en el JARVIS anterior | Para qué |
|---|---|---|
| Claves cifradas (DPAPI) | `jarvis/brain/secrets.py` | Guardar claves cifradas en el PC |
| Guardado seguro | `jarvis/brain/safefile.py` | Escribir archivos sin dejarlos a medias |
| Tapar secretos | `jarvis/brain/redact.py` | Quitar claves de textos y registros |
| Conexión con Claude | `jarvis/brain/providers.py` | Hablar con Claude, caché y reintentos |
| Gasto | `jarvis/brain/costs.py` | Precios y registro de gasto |
| Voz | `jarvis/speech_output.py` | Que JARVIS hable |
| Dictado | `jarvis/voice_input.py` | Hablarle a JARVIS (Whisper local) |
| Escudo de prompts | `jarvis/brain/prompt_guard.py` | Detectar instrucciones maliciosas en textos de fuera |
| Agentes en Markdown | `agents/*.md` | Formato de un agente por archivo |
