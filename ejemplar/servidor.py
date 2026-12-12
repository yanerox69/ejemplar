"""Servidor MCP de Ejemplar: 5 herramientas, por stdio (local) o HTTP (Render).

HTTP: /mcp (MCP streamable), /salud, /api/banco, /api/demo, /api/ejemplos
y /.well-known/wellknown-verify.txt.
"""

from __future__ import annotations

import json
import os
import re
import time

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from pathlib import Path

from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

from . import agente, aislado, certificado, explicar, ficha, huecos
from . import demo as demo_mod

MAX_TEXTO = 20_000  # caracteres por ficha o código: protege el servidor público
PAGINA = Path(__file__).with_name("demo.html")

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


MAX_FICHA_DEMO = 2_000  # la demo pública solo acepta fichas propias pequeñas
DEMOS_POR_HORA = 10  # por IP: protege la cuota gratuita de Gemini
_demos: dict[str, list[float]] = {}


PRUEBAS_POR_HORA = 120  # por IP: cada prueba arranca un proceso aislado
_pruebas: dict[str, list[float]] = {}


def _permitido(ip: str, registro: dict[str, list[float]] = _demos, limite: int = DEMOS_POR_HORA) -> bool:
    ahora = time.time()
    recientes = [t for t in registro.get(ip, []) if ahora - t < 3600]
    registro[ip] = recientes + [ahora] if len(recientes) < limite else recientes
    return len(recientes) < limite


def _ip(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]


async def _json(request: Request) -> dict:
    try:
        datos = await request.json()
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        raise ficha.FichaInvalida("Envía JSON: {\"id_banco\": \"iva\", \"codigo\": \"…\"}.")
    return datos


def _probar_demo(contrato: dict, codigo: str) -> dict:
    """Contrato público + huecos; si hay código, también el informe explicado y el certificado."""
    r = {"contrato": contrato, "huecos": huecos.buscar_huecos(contrato)}
    if codigo.strip():
        informe = explicar.explicar_fallos(aislado.probar(contrato, codigo), codigo)
        r["informe"] = informe
        r["certificado_html"] = certificado.emitir_certificado(contrato, codigo, informe)["html"]
    return r


async def probar(request: Request) -> JSONResponse:
    """Demo web: prueba código propio contra una ficha del banco o una ficha pegada. Sin modelo."""
    if not _permitido(_ip(request), _pruebas, PRUEBAS_POR_HORA):
        return JSONResponse({"error": f"Máximo {PRUEBAS_POR_HORA} pruebas por hora."}, status_code=429)
    try:
        datos = await _json(request)
        if datos.get("id_banco"):
            contrato = ficha.publico(ficha.ficha_del_banco(str(datos["id_banco"])))
        elif datos.get("contrato"):  # contrato ampliado con las respuestas del analista
            _limitar("contrato", json.dumps(datos["contrato"]))
            contrato = ficha.validar(datos["contrato"])
        else:
            texto = str(datos.get("ficha", ""))
            if len(texto) > MAX_FICHA_DEMO:
                raise ficha.FichaInvalida(f"La ficha de la demo admite como mucho {MAX_FICHA_DEMO} caracteres.")
            contrato = ficha.publico(ficha.leer_ficha(texto, datos.get("funcion") or None))
        codigo = _limitar("codigo", str(datos.get("codigo", "")))
    except ficha.FichaInvalida as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return JSONResponse(await run_in_threadpool(_probar_demo, contrato, codigo))


async def pagina(_: Request) -> HTMLResponse:
    return HTMLResponse(PAGINA.read_text(encoding="utf-8"))


async def demo(request: Request) -> JSONResponse:
    ip = _ip(request)
    if not _permitido(ip):
        return JSONResponse({"error": f"Máximo {DEMOS_POR_HORA} demos por hora. Mira /api/ejemplos."},
                            status_code=429)
    try:
        datos = await request.json()
        if not isinstance(datos, dict):
            raise ValueError
    except ValueError:
        return JSONResponse({"error": "Envía JSON: {\"id_banco\": \"iva\"} o {\"ficha\": \"…\"}."}, status_code=400)
    try:
        if datos.get("id_banco"):
            contrato = ficha.ficha_del_banco(str(datos["id_banco"]))
        else:
            texto = str(datos.get("ficha", ""))
            if len(texto) > MAX_FICHA_DEMO:
                raise ficha.FichaInvalida(f"La ficha de la demo admite como mucho {MAX_FICHA_DEMO} caracteres.")
            contrato = ficha.leer_ficha(texto, datos.get("funcion") or None)
    except ficha.FichaInvalida as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    nombre, responder = agente.modelo(os.environ.get("DEMO_MODELO", "gemini"))
    try:
        r = await run_in_threadpool(demo_mod.respuesta_demo, contrato, responder, nombre)
    except (httpx.HTTPError, RuntimeError, KeyError) as e:
        print(f"demo: fallo del modelo: {type(e).__name__}: {e}", flush=True)  # log de Render
        return JSONResponse({"error": "El modelo no respondió (¿cuota agotada?). Mira /api/ejemplos."},
                            status_code=503)
    return JSONResponse(r)


async def ejemplos(_: Request) -> JSONResponse:
    return JSONResponse(demo_mod.ejemplos_guardados())


async def wellknown(_: Request) -> PlainTextResponse:
    token = os.environ.get("WELLKNOWN_VERIFY", "").strip()
    # solo se publica una línea de verificación: si alguien pega ahí otra cosa (una clave), no sale
    if not re.fullmatch(r"wellknown-verify=wk-[A-Za-z0-9_-]+", token):
        return PlainTextResponse("", status_code=404)
    return PlainTextResponse(token + "\n")


def crear_app():
    app = mcp.streamable_http_app()
    app.router.routes.extend([
        Route("/", pagina),
        Route("/api/probar", probar, methods=["POST"]),
        Route("/salud", salud),
        Route("/api/banco", banco),
        Route("/api/demo", demo, methods=["POST"]),
        Route("/api/ejemplos", ejemplos),
        Route("/.well-known/wellknown-verify.txt", wellknown),
    ])
    app.add_middleware(CORSMiddleware, allow_origin_regex=r"https://([\w-]+\.)*(nativelyai\.app|native\.builder)",
                       allow_methods=["GET", "POST"], allow_headers=["*"])
    return app


app = crear_app()
