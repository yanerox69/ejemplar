"""Certificado de prueba legible por quien no programa: casos, resultados y huellas SHA-256."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from html import escape

from .ficha import ERROR


def huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def huella_contrato(contrato: dict) -> str:
    # solo lo que ve el agente: los casos ocultos no entran en la huella pública
    visible = {k: contrato[k] for k in ("funcion", "parametros", "texto", "casos") if k in contrato}
    return huella(json.dumps(visible, sort_keys=True, ensure_ascii=False))


def emitir_certificado(contrato: dict, codigo: str, informe: dict,
                       respuestas: list[dict] | None = None, ahora: datetime | None = None) -> dict:
    """Devuelve {aprobado, huellas, markdown, html}. `respuestas`: [{pregunta, respuesta}] del analista."""
    fecha = (ahora or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    datos = {
        "titulo": contrato.get("titulo") or contrato["funcion"],
        "firma": f"{contrato['funcion']}({', '.join(contrato['parametros'])})",
        "fecha": fecha,
        "aprobado": informe["aprobados"] == informe["total"] and not informe["problemas"],
        "aprobados": informe["aprobados"],
        "total": informe["total"],
        "motor": informe.get("motor", "local"),
        "proveedor": informe.get("proveedor"),
        "huella_codigo": huella(codigo),
        "huella_contrato": huella_contrato(contrato),
        "casos": informe["casos"],
        "problemas": informe["problemas"],
        "respuestas": respuestas or [],
        "codigo": codigo,
    }
    return {"aprobado": datos["aprobado"],
            "huellas": {"codigo": datos["huella_codigo"], "contrato": datos["huella_contrato"]},
            "markdown": _markdown(datos), "html": _html(datos)}


def _v(v) -> str:
    return "error" if v == ERROR else json.dumps(v, ensure_ascii=False)


def _veredicto(d: dict) -> str:
    if d["aprobado"]:
        return f"CUMPLE: {d['aprobados']} de {d['total']} casos"
    return f"NO CUMPLE: {d['aprobados']} de {d['total']} casos"


def _motor(d: dict) -> str:
    return d["motor"] + (f" ({d['proveedor']})" if d["proveedor"] else "")


def _markdown(d: dict) -> str:
    filas = "\n".join(f"| {'✅' if c['ok'] else '❌'} | `{_v(c['entrada'])}` | `{_v(c['esperado'])}` "
                      f"| `{_v(c['obtenido'])}` |" for c in d["casos"])
    respuestas = "\n".join(f"- **{r['pregunta']}** {r['respuesta']}" for r in d["respuestas"])
    problemas = "\n".join(f"- {p}" for p in d["problemas"])
    return f"""# Certificado de prueba: {d['titulo']}

**{_veredicto(d)}**

- Función: `{d['firma']}`
- Fecha: {d['fecha']}
- Motor: {_motor(d)}
- Huella SHA-256 del código: `{d['huella_codigo']}`
- Huella SHA-256 del contrato: `{d['huella_contrato']}`
{chr(10) + '## Problemas' + chr(10) + problemas + chr(10) if problemas else ''}
## Casos

| | Entrada | Esperado | Obtenido |
|---|---|---|---|
{filas}
{chr(10) + '## Respuestas del analista' + chr(10) + respuestas + chr(10) if respuestas else ''}
## Código probado

```python
{d['codigo'].strip()}
```

---
Revisado y aprobado por: ______________________  Fecha: ____________

Cualquier cambio en el código o en los ejemplos cambia su huella: si no coinciden, el certificado no vale.
"""


def _html(d: dict) -> str:
    e = escape
    filas = "".join(
        f"<tr class='{'ok' if c['ok'] else 'mal'}'><td>{'✅' if c['ok'] else '❌'}</td>"
        f"<td><code>{e(_v(c['entrada']))}</code></td><td><code>{e(_v(c['esperado']))}</code></td>"
        f"<td><code>{e(_v(c['obtenido']))}</code></td>"
        f"<td>{e(c.get('explicacion') or '')}</td></tr>" for c in d["casos"])
    problemas = "".join(f"<li>{e(p)}</li>" for p in d["problemas"])
    respuestas = "".join(f"<li><b>{e(r['pregunta'])}</b> {e(r['respuesta'])}</li>" for r in d["respuestas"])
    color = "#137333" if d["aprobado"] else "#b3261e"
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Certificado: {e(d['titulo'])}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1f1f1f}}
.veredicto{{font-size:1.4rem;font-weight:700;color:{color}}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ddd;padding:.4rem;text-align:left;vertical-align:top}}
tr.mal{{background:#fdecea}}code{{font-size:.9em;word-break:break-all}}pre{{background:#f6f8fa;padding:1rem;overflow:auto}}
.firma{{margin-top:2rem;border-top:1px solid #999;padding-top:1rem}}
</style></head><body>
<h1>Certificado de prueba: {e(d['titulo'])}</h1>
<p class="veredicto">{e(_veredicto(d))}</p>
<ul>
<li>Función: <code>{e(d['firma'])}</code></li>
<li>Fecha: {e(d['fecha'])}</li>
<li>Motor: {e(_motor(d))}</li>
<li>Huella SHA-256 del código: <code>{d['huella_codigo']}</code></li>
<li>Huella SHA-256 del contrato: <code>{d['huella_contrato']}</code></li>
</ul>
{'<h2>Problemas</h2><ul>' + problemas + '</ul>' if problemas else ''}
<h2>Casos</h2>
<table><tr><th></th><th>Entrada</th><th>Esperado</th><th>Obtenido</th><th>Explicación</th></tr>{filas}</table>
{'<h2>Respuestas del analista</h2><ul>' + respuestas + '</ul>' if respuestas else ''}
<h2>Código probado</h2><pre><code>{e(d['codigo'].strip())}</code></pre>
<p class="firma">Revisado y aprobado por: ______________________ &nbsp; Fecha: ____________</p>
<p><small>Cualquier cambio en el código o en los ejemplos cambia su huella: si no coinciden, el certificado no vale.</small></p>
</body></html>"""
