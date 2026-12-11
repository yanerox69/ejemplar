"""Servidor MCP de Ejemplar: 5 herramientas, por stdio (local) o HTTP (Render).

HTTP: /mcp (MCP streamable), /salud, /api/banco y /.well-known/wellknown-verify.txt.
"""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route

from . import aislado, certificado, explicar, ficha, huecos

MAX_TEXTO = 20_000  # caracteres por ficha o código: protege el servidor público

INSTRUCCIONES = """Ejemplar comprueba que el código cumple los ejemplos de un analista.
Ciclo recomendado: leer_ficha → buscar_huecos (pregunta al humano lo que falte) → escribe el código →
probar_codigo → explicar_fallo si algo falla → corrige y vuelve a probar → emitir_certificado cuando todo pase.
El código solo puede importar decimal, datetime, math, re, json y statistics."""

mcp = FastMCP(
    "ejemplar",
    instructions=INSTRUCCIONES,
    stateless_http=True,
    json_response=True,
    # servidor público sin sesiones ni datos privados: se acepta cualquier Host (Render, proxys)
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


def _limitar(nombre: str, texto: str) -> str:
    if len(texto) > MAX_TEXTO:
        raise ficha.FichaInvalida(f"'{nombre}' es demasiado largo (máximo {MAX_TEXTO} caracteres).")
    return texto


@mcp.tool()
def leer_ficha(texto: str = "", id_banco: str = "", funcion: str = "") -> dict:
    """Convierte una ficha (tabla Markdown, CSV o JSON) en un contrato con la función, sus
    parámetros y los casos de ejemplo. Avisa de contradicciones entre ejemplos.
    Usa `id_banco` (por ejemplo "iva") para cargar una ficha del banco de ejemplo.
    `funcion` (por ejemplo "sumar(a, b)") solo hace falta si la ficha CSV no la dice."""
    if id_banco:
        return ficha.publico(ficha.ficha_del_banco(id_banco))
    return ficha.publico(ficha.leer_ficha(_limitar("texto", texto), funcion or None))


@mcp.tool()
def buscar_huecos(contrato: dict) -> list[dict]:
    """Busca casos que los ejemplos no cubren (cero, negativos, vacíos, límites entre tramos,
    redondeo, 29 de febrero) y devuelve preguntas en lenguaje llano para el analista.
    Pregúntaselas al humano en vez de adivinar."""
    return huecos.buscar_huecos(ficha.validar(contrato))


@mcp.tool()
def probar_codigo(contrato: dict, codigo: str) -> dict:
    """Ejecuta el código Python en un entorno aislado contra todos los casos del contrato
    y devuelve qué pasó en cada uno (esperado, obtenido, ok) y cuántos aprueban."""
    return aislado.probar(ficha.validar(contrato), _limitar("codigo", codigo))


@mcp.tool()
def explicar_fallo(resultado: dict, codigo: str = "") -> dict:
    """Explica en español llano por qué falló cada caso de un resultado de probar_codigo
    (redondeo bancario, coma flotante, límites, mayúsculas, validaciones) y cómo arreglarlo."""
    if not isinstance(resultado, dict) or not isinstance(resultado.get("casos"), list):
        raise ficha.FichaInvalida("'resultado' debe ser lo que devuelve probar_codigo.")
    resultado = {"problemas": [], **resultado}
    return explicar.explicar_fallos(resultado, _limitar("codigo", codigo))


@mcp.tool()
def emitir_certificado(contrato: dict, codigo: str, respuestas: list[dict] | None = None) -> dict:
    """Vuelve a probar el código y emite el certificado (Markdown y HTML) con los casos,
    los resultados, las huellas SHA-256 del código y del contrato, la fecha y un espacio
    para la firma del analista. `respuestas`: [{pregunta, respuesta}] que dio el analista."""
    contrato = ficha.validar(contrato)
    codigo = _limitar("codigo", codigo)
    informe = explicar.explicar_fallos(aislado.probar(contrato, codigo), codigo)
    respuestas = [{"pregunta": str(r.get("pregunta", "")), "respuesta": str(r.get("respuesta", ""))}
                  for r in (respuestas or []) if isinstance(r, dict)]
    return certificado.emitir_certificado(contrato, codigo, informe, respuestas)


async def salud(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "servicio": "ejemplar"})


async def banco(_: Request) -> JSONResponse:
    return JSONResponse([{"id": f["id"], "titulo": f["titulo"]} for f in ficha.cargar_banco()])


async def wellknown(_: Request) -> PlainTextResponse:
    token = os.environ.get("WELLKNOWN_VERIFY", "")
    return PlainTextResponse(token + "\n" if token else "", status_code=200 if token else 404)


def crear_app():
    app = mcp.streamable_http_app()
    app.router.routes.extend([
        Route("/salud", salud),
        Route("/api/banco", banco),
        Route("/.well-known/wellknown-verify.txt", wellknown),
    ])
    app.add_middleware(CORSMiddleware, allow_origin_regex=r"https://[\w-]+\.nativelyai\.app",
                       allow_methods=["GET", "POST"], allow_headers=["*"])
    return app


app = crear_app()
