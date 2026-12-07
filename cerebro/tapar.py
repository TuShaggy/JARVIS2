"""Tapa claves y contraseñas antes de que un texto se escriba o salga de JARVIS.

Se tapan los valores exactos de las claves guardadas y, además, todo lo que tenga forma de clave.
Si no se puede comprobar un texto, no se escribe."""
import json
import logging
import re

OCULTO = "[oculto]"
_conocidas = set()  # valores exactos de las claves guardadas o leídas en esta sesión

_NOMBRE = (r"(?:password|passwd|pwd|contrase[ñn]a|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|"
           r"private[_-]?key|credential|refresh[_-]?token|bridge[_-]?pass)")
_PATRONES = [
    # formas de claves reales: OpenAI/Anthropic, GitHub, AWS, Google, Slack, npm, PyPI, Tavily, Stripe, HF, JWT
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|(?:AKIA|ASIA)[0-9A-Z]{16}|"
                r"AIza[\w-]{30,}|xox[abprs]-[\w-]{10,}|npm_[A-Za-z0-9]{30,}|pypi-[\w-]{30,}|tvly-[\w-]{16,}|"
                r"(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}|hf_[A-Za-z0-9]{30,}|"
                r"eyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]{6,})"), OCULTO),
    (re.compile(r"(?i)\b((?:proxy-)?authorization|x-api-key|set-cookie|cookie)\b([\"']?\s*[:=]\s*)[^\r\n]+"),
     r"\1\2" + OCULTO),
    (re.compile(r"(?i)\b((?:bearer|basic)\s+)(?=[\w.~+/=-]*[0-9.=_])[\w.~+/=-]{8,}"), r"\1" + OCULTO),
    # usuario:contraseña@ en una dirección
    (re.compile(r"(\b[a-zA-Z][\w+.-]*://[^/\s:@\"']*):[^/\s@\"']+@"), r"\1:" + OCULTO + "@"),
    (re.compile(r"(\b[a-zA-Z][\w+.-]*://)[^/\s:@\"']{12,}@"), r"\1" + OCULTO + "@"),
    (re.compile(r"(?i)([?&](?:token|key|secret|password|sig|signature|auth|access_token|api_key)=)[^&\s\"']+"),
     r"\1" + OCULTO),
    # nombre = "valor"  ·  "nombre": "valor"
    (re.compile(rf"(?i)({_NOMBRE}[\w-]{{0,30}}[\"']?(?:\s*:\s*[\w\[\], |.]{{1,30}}?)?\s*(?:=>|==|!=|[:=])\s*[rbuf]?)"
                r"([\"'])(?!\[oculto\])[^\"'\r\n]{3,}\2"), r"\1\2" + OCULTO + r"\2"),
    # NOMBRE=valor sin comillas: palabra larga con algún número, nunca una llamada como get_token()
    (re.compile(rf"(?i)({_NOMBRE}[\w-]{{0,30}}\s*[=:]\s*)(?=[\w+/=.-]*\d)[\w+/=.-]{{8,}}(?![\w(\[])"),
     r"\1" + OCULTO),
]
_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL)


def recordar(valor):
    """A partir de ahora ese valor exacto se tapa, tenga la forma que tenga."""
    if valor:
        # y sus formas escapadas (repr, bytes, JSON): así salen en trazas las contraseñas con comillas, \ o ñ
        formas = {valor, repr(valor)[1:-1], repr(valor.encode())[2:-1],
                  json.dumps(valor)[1:-1], json.dumps(valor, ensure_ascii=False)[1:-1]}
        _conocidas.update(formas | {f.replace("\\'", "'").replace("'", "\\'") for f in formas})


def tapar(texto):
    """Devuelve (texto con las claves como «[oculto]», cuántas se han tapado)."""
    texto, total = str(texto or ""), 0
    for valor in sorted(_conocidas, key=len, reverse=True):
        total += texto.count(valor)
        texto = texto.replace(valor, OCULTO)
    texto, n = _PEM.subn(lambda m: OCULTO + "\n" * m.group().count("\n"), texto)
    total += n
    for patron, cambio in _PATRONES:
        texto, n = patron.subn(cambio, texto)
        total += n
    return texto, total


class FiltroClaves(logging.Filter):
    """Va en cada manejador del registro: ninguna línea ni traza se escribe sin pasar por aquí."""

    def filter(self, record):
        try:
            texto, n = tapar(record.getMessage())
        except Exception:
            texto, n = "[línea omitida: no se pudo comprobar si llevaba claves]", 1
        if n:
            record.msg, record.args = texto, ()
        for campo in ("exc_text", "stack_info"):
            try:
                valor = getattr(record, campo)
                if campo == "exc_text" and not valor and record.exc_info:
                    valor = logging.Formatter().formatException(record.exc_info)
                if valor:
                    setattr(record, campo, tapar(valor)[0])
            except Exception:
                setattr(record, campo, "[traza omitida: no se pudo comprobar si llevaba claves]")
        return True
