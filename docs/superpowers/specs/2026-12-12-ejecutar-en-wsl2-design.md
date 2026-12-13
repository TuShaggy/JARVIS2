# 3.5 — Ejecutar en WSL2 lo que escriben los agentes

## Para qué

Saber si el programa construido funciona, sin que pueda tocar Windows ni las claves.

## Enfoques

- **A.** Botón «Probar» en `listo`, sin gastar IA. No corrige nada.
- **B (elegido por el usuario).** Se prueba solo y, si falla, se corrige. Hasta 2 llamadas más por encargo.

## Qué pasa en un encargo

1. Terminados los pasos, si hay `main.py` (o un único `.py`) se ejecuta. Sin `.py` (p. ej. una web) no se prueba. Si hay varios y ninguno es `main.py`, no se prueba y se dice.
2. Si sale con error, una llamada a Sonnet recibe la salida tapada y los archivos, y los corrige. Se vuelve a probar. Dos correcciones como mucho (7 llamadas por encargo en total; todas cuentan en el tope diario).
3. No se corrige, solo se informa, si sigue en marcha a los 30 s (p. ej. un juego o un programa con ventana): no se puede probar solo.
4. `listo` enseña el resultado (funciona, falla, no se ha podido probar y por qué) y la salida. Si tras dos correcciones falla, el encargo sale como «a medias».
5. A los agentes se les dice: entrada en `main.py` y sin red al ejecutarse. Si pide datos por teclado, escriben respuestas de ejemplo en `entrada.txt`, que se le pasan al probar. Si usa librerías, las apuntan en `requirements.txt`.

## El encierro

- Distribución propia `jarvis`, aparte de la de Docker. La instala el usuario una vez, con un comando que ejecuta él, sabiendo antes cuánto descarga; si no está, no se prueba y `listo` lo dice.
- Usuario sin permisos de administrador y sin `sudo`.
- En `wsl.conf`: sin montar discos de Windows, sin lanzar programas de Windows y sin su `PATH`. No se pasan variables de Windows.
- Red cortada en cada ejecución (`unshare -rn`), no en `.wslconfig`, que afectaría a Docker.
- El canal de WSL con Windows (`AF_VSOCK`) no lo corta lo anterior: se bloquea con un filtro seccomp.
- Los archivos entran por la entrada estándar; ningún nombre escrito por la IA va en una línea de shell.
- Cada ejecución tiene carpeta de trabajo, `HOME` y `/tmp` nuevos y desechables, y no deja procesos vivos.
- Topes de memoria, procesos y tamaño de disco, para no agotar la máquina de WSL2 (compartida con Docker).
- `/mnt` (incluido `/mnt/wsl`, compartido con Docker) queda oculto y el programa no puede destaparlo.
- El corte de 30 s se aplica dentro de Linux; la salida se limita mientras se lee y se tapa antes de ir a Claude, a `listo`, al historial o al registro.

## Librerías

- Se bajan de PyPI antes de probar, en un paso aparte con red: solo paquetes compilados (`--only-binary=:all:`), así nada se ejecuta al instalar.
- Cada línea de `requirements.txt` es un nombre con versión opcional; ni direcciones ni opciones.
- Van a un entorno desechable del encargo, con tope de disco. Después se corta la red.
- `listo` dice qué se ha bajado.

## Contrato y HUD

- `listo` gana los campos `prueba` (texto, el resultado) y `salida` (texto). El HUD los pinta solo como texto.
- Probar y corregir aparecen como tareas en `progreso`.
- El coste previsto de la ficha no cuenta las correcciones; el real de `listo` sí.
- Sin mensajes nuevos ni botones nuevos. Se apunta en la tarea 3.5 del plan que cambia el contrato.

## Comprobación

- Con una clave falsa en Windows, un programa intenta leerla, montar `C:`, ver `/mnt/wsl`, lanzar un `.exe`, usar `sudo` y salir a la red: todo debe fallar.
- Las pruebas normales y el simulador no necesitan WSL ni gastan IA.
- El usuario la verifica con un comando antes del commit.

## Fuera

Webs (tarea 3.6), programas con ventana propia y ejecutar a mano lo ya entregado.

## Queda para quien lo construya

La imagen de Linux (la que menos descargue y traiga Python) y el tope de letras de la salida.
