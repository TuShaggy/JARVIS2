# Ejecutar en WSL2 (tarea 3.5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lo que escriben los agentes en Python se prueba solo dentro de un encierro en Linux y, si falla, se corrige.

**Architecture:** `cerebro/encierro.py` empaqueta los archivos del encargo en un tar y lo manda por la entrada estándar a `wsl.exe -d jarvis --exec python3 -c <dentro.py>`. `dentro.py` corre en Linux y devuelve un JSON. `cerebro/encargo.py` llama a la prueba al acabar los pasos y pide hasta dos correcciones.

**Tech Stack:** Python estándar, WSL2 con Debian, `unshare`, `pip --only-binary`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-ejecutar-en-wsl2-design.md`

## Global Constraints

- Nada de claves reales en ninguna prueba. La salida pasa por `tapar.tapar` antes de salir de `encierro.py`.
- 30 s por ejecución, 120 s para bajar librerías, 512 MB de memoria y de disco temporal, 4000 letras de salida, 20 librerías.
- Dos correcciones como mucho, con `sonnet`; 7 llamadas por encargo en total, dentro del tope diario.
- Ningún nombre ni texto escrito por la IA entra en una línea de shell.
- Las pruebas normales y el simulador no usan WSL ni IA: la prueba real solo corre con `JARVIS_PRUEBA_WSL=1`.
- Un solo commit al final, en español, cuando el usuario haya verificado.

## Review Focus

- Programa con ventana (`tkinter`): sale como «no se puede probar», sin gastar correcciones.
- Programa que necesita internet: la corrección contesta sin archivos y se para ahí.
- `requirements.txt` con una dirección, `-r`, `--index-url` o una librería que no existe: no se baja nada raro y se dice.
- Salida enorme, binaria o sin fin (`while True: print`): recortada, sin colgar JARVIS.
- WSL apagado, sin la distribución o `wsl.exe` colgado: el encargo se entrega igual y `listo` dice por qué no se probó.

---

### Task 1: El encierro

**Files:**
- Create: `cerebro/encierro.py`, `cerebro/dentro.py`, `cerebro/instalar_linux.py`
- Test: `pruebas/test_encierro.py` (sin WSL), `pruebas/test_encierro_real.py` (solo con `JARVIS_PRUEBA_WSL=1`)

**Interfaces:**
- Produces: `encierro.principal(nombres: list[str]) -> str | None`: `main.py`, o el único `.py`.
- Produces: `encierro.librerias(texto: str) -> list[str]`: líneas válidas de `requirements.txt`; `ValueError` si hay una que no sea `nombre` con versiones opcionales, o más de 20.
- Produces: `encierro.probar(carpeta: Path, nombres: list[str], programa: str) -> dict` con `estado` (`funciona`, `falla`, `sigue`, `sin_probar`), `motivo` (str), `salida` (str) y `bajado` (list[str]). Nunca lanza.

- [ ] **Step 1: Pruebas sin WSL** (en `test_encierro.py`)

```python
def test_principal():
    assert encierro.principal(["a.py", "main.py"]) == "main.py"
    assert encierro.principal(["juego.py", "x.txt"]) == "juego.py"
    assert encierro.principal(["a.py", "b.py"]) is None

@pytest.mark.parametrize("mala", ["-r otro.txt", "--index-url http://x", "git+https://x", "../paquete", "a @ http://x"])
def test_librerias_rechaza(mala):
    with pytest.raises(ValueError):
        encierro.librerias(mala)

def test_librerias_vale():
    assert encierro.librerias("# nota\nrequests>=2,<3\n\nrich\n") == ["requests>=2,<3", "rich"]

def test_sin_wsl_no_lanza_y_no_pasa_wslenv(tmp_path, monkeypatch):
    # subprocess.run falso: comprueba que env no lleva WSLENV y lanza FileNotFoundError
    assert encierro.probar(tmp_path, [], "main.py")["estado"] == "sin_probar"
```

Más dos con `subprocess.run` falso: `TimeoutExpired` y una respuesta que no es JSON dan `sin_probar`; una clave falsa (`sk-` + 20 letras) en `salida` sale como `[oculto]`.

- [ ] **Step 2: Verlas fallar.** `python -m pytest pruebas/test_encierro.py -q`
- [ ] **Step 3: Instalador.** `python -m cerebro.instalar_linux`, lo ejecuta el usuario: dice qué va a bajar y cuánto (medirlo al escribirlo) y pide `s`. Luego `wsl --install -d Debian --name jarvis --no-launch`, como root instala `python3 python3-pip`, crea el usuario `jarvis` sin `sudo`, escribe `/etc/wsl.conf` (`[automount] enabled=false`, `mountFsTab=false`; `[interop] enabled=false`, `appendWindowsPath=false`; `[user] default=jarvis`) y hace `wsl --terminate jarvis`. Comprobar antes `wsl --version` (`--name` pide 2.4.4 o más). Pedir al usuario que lo ejecute.
- [ ] **Step 4: Probar la cadena `unshare` en la distribución real** antes de seguir. Si no deja montar `proc` o `tmpfs` sin ser administrador, o poner el filtro seccomp, parar y contárselo al usuario.
- [ ] **Step 5: `dentro.py`** en tres fases, cada una relanzando el mismo código:
  1. `unshare -rm`: `tmpfs` de 512 MB en `/tmp`, sacar el tar ahí (solo archivos normales, `filter="data"`), y si hay librerías, `pip install --only-binary=:all: --target /tmp/libs`, 120 s.
  2. `unshare --net --pid --fork --mount --mount-proc`: `tmpfs` de solo lectura sobre `/mnt`, `/home`, `/var/tmp` y `/run`, y de 16 MB sobre `/dev/shm`. Lo único grande que se puede escribir es `/tmp`.
  3. `unshare -U` (así el programa no puede desmontar nada): `python3 <programa>` con `HOME` y carpeta en `/tmp`, `PYTHONPATH=/tmp/libs`, entrada de `entrada.txt` o vacía, `RLIMIT_AS` (512 MB), `RLIMIT_NPROC` (16), `RLIMIT_FSIZE` (`shortcut:` la memoria se limita por proceso; con cgroups si hiciera falta un tope total), 30 s, leyendo como mucho 4000 letras finales.

  Antes de lanzar el programa, un filtro seccomp (con `ctypes`, tras `PR_SET_NO_NEW_PRIVS`): `unshare --net` no corta `AF_VSOCK`, el canal de WSL con Windows. Prohíbe `socket(AF_VSOCK)` e `io_uring_setup`, y cualquier llamada de otra arquitectura (incluida x32). Si el filtro no se puede poner, no se ejecuta.

  Clasificación: código 0 `funciona`; a los 30 s `sigue`; `no display name` o `cannot connect to display` en la salida `sin_probar` («tiene ventana propia»); lo demás `falla`. El JSON es lo único que escribe en su salida.
- [ ] **Step 6: `encierro.py`.** Valida librerías antes de llamar (`ValueError` da `falla` con el motivo, para que se corrija). `subprocess.run` con lista de argumentos, el tar en `input`, `env` sin `WSLENV`, `timeout=200` y `creationflags=subprocess.CREATE_NO_WINDOW`.
- [ ] **Step 7: Prueba real** (`test_encierro_real.py`). Archivo en `tmp_path` de Windows con clave falsa; un programa imprime `NO <intento>` por cada uno que falla: leerlo por `/mnt/<letra>/…`, `mount -t drvfs C:`, desmontar `/mnt`, ver `/mnt/wsl`, lanzar `cmd.exe`, `sudo`, abrir `1.1.1.1:443`, crear un socket `AF_VSOCK`. `assert salida.count("NO ") == 8`. Además: `while True: pass` da `sigue`; un archivo dejado en `/tmp` y `HOME` no está en la siguiente; `pip` con `rich` funciona y el programa lo importa; pedir 2 GB falla.
- [ ] **Step 8: Pasar las pruebas.** `$env:JARVIS_PRUEBA_WSL=1; python -m pytest pruebas/test_encierro.py pruebas/test_encierro_real.py -v`

### Task 2: Probar y corregir en el encargo

**Files:**
- Modify: `docs/CONTRATO.md`, `cerebro/encargo.py`, `pruebas/conftest.py`
- Test: `pruebas/test_encargo.py`

**Interfaces:**
- Consumes: `encierro.principal`, `encierro.probar` (llamadas como `encierro.x`, para poder sustituirlas).
- Produces: `datos` de `listo` con `prueba` (str) y `salida` (str), ambos opcionales.

- [ ] **Step 1: Contrato.** Añadir `prueba` y `salida` a la fila `listo` y una línea: se prueba al acabar los pasos, con tareas «Probarlo» y «Corregir» en `progreso`; el coste previsto no cuenta las correcciones.
- [ ] **Step 2: Pruebas.** En `conftest.py`, la fixture sustituye `encierro.probar` por uno que da `sin_probar`, salvo en `test_encierro*.py`. En `test_encargo.py`, con `encierro.probar` devolviendo una lista de resultados:
  - `falla`, `funciona`: 1 llamada más con la salida dentro, modelo `claude-sonnet-5-5`; título «Tu encargo está listo».
  - `falla` tres veces: exactamente 2 correcciones y título «Me he quedado a medias», con `salida`.
  - `sigue` y `sin_probar`: ninguna llamada más, con `prueba` explicándolo.
  - `falla` y corrección sin ningún archivo: se para, no vuelve a probar.
  - Solo `index.html`: no se llama a `probar` y no hay `prueba`.
  - `a.py` y `b.py`: no se llama a `probar`; `prueba` lo dice.
- [ ] **Step 3: Verlas fallar.** `python -m pytest pruebas/test_encargo.py -q`
- [ ] **Step 4: `encargo.py`.** `Trabajo._probar()` entre los pasos y `_final`. Sacar de `_hacer_paso` lo que mete los archivos en el texto y lo que guarda la respuesta, para usarlo también al corregir. Añadir a `ESCRIBIR`: en Python, entrada en `main.py`; al probarlo no hay red ni ventana; si pide datos, respuestas de ejemplo en `entrada.txt`; librerías en `requirements.txt`. La corrección dice además: si falla solo por falta de internet o de pantalla, no devuelvas archivos. `_final` pone `prueba` (con lo bajado) y `salida`, y apunta «Prueba: …».
- [ ] **Step 5: Pasarlas.** `python -m pytest pruebas -q`

### Task 3: HUD, simulador y documentos

**Files:**
- Modify: `hud/panel.js`, `hud/panel.css`, `pruebas/simulador.py`, `pruebas/test_panel.py`, `docs/DECISIONES.md`, `docs/PLAN.md`

- [ ] **Step 1: Prueba.** En `test_panel.py`, `listo` con `prueba` y `salida` hostiles: aparecen como texto y no se ejecutan.
- [ ] **Step 2: `panel.js`.** Dos `dato(…)` en `listo`, «PRUEBA» y «SALIDA»; en `panel.css`, la salida con tope de alto, desplazamiento y conservando los espacios.
- [ ] **Step 3: Simulador.** Su `listo` manda `prueba` y `salida` de ejemplo.
- [ ] **Step 4: Todo.** `python -m pytest pruebas -q` desde PowerShell.
- [ ] **Step 5:** Apuntar la decisión en `DECISIONES.md`, pasar `revisor`, pedir al usuario que verifique (simulador y prueba real) y, con su visto bueno, marcar 3.5 y hacer el commit.
