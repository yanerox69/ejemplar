"""Línea de comandos: ejemplar probar | huecos | construir | servidor."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

from . import aislado, certificado, explicar, ficha, huecos


def _contrato(origen: str, funcion: str | None) -> dict:
    """`origen` es una ruta a la ficha o el id de una ficha del banco."""
    ruta = Path(origen)
    if ruta.is_file():
        return ficha.leer_ficha(ruta.read_text(encoding="utf-8"), funcion)
    return ficha.ficha_del_banco(origen)


def _v(v) -> str:
    return "error" if v == ficha.ERROR else json.dumps(v, ensure_ascii=False)


def probar(args) -> int:
    contrato = _contrato(args.ficha, args.funcion)
    codigo = Path(args.codigo).read_text(encoding="utf-8")
    informe = explicar.explicar_fallos(aislado.probar(contrato, codigo, args.ocultos), codigo)
    for aviso in contrato["contradicciones"]:
        print(f"⚠ {aviso}")
    for c in informe["casos"]:
        print(f"{'✅' if c['ok'] else '❌'} {_v(c['entrada'])} → esperado {_v(c['esperado'])}, "
              f"obtenido {_v(c['obtenido'])}")
        if c["explicacion"]:
            print(f"   {c['explicacion']}")
    for linea in informe["resumen"]:
        print(linea)
    print(f"Resultado: {informe['aprobados']}/{informe['total']}")
    if args.certificado:
        cert = certificado.emitir_certificado(contrato, codigo, informe)
        salida = Path(args.certificado)
        salida.write_text(cert["markdown"] if salida.suffix == ".md" else cert["html"], encoding="utf-8")
        print(f"Certificado: {salida}")
    return 0 if informe["aprobados"] == informe["total"] and not informe["problemas"] else 1


def preguntar(args) -> int:
    contrato = _contrato(args.ficha, args.funcion)
    for aviso in contrato["contradicciones"]:
        print(f"⚠ {aviso}")
    lista = huecos.buscar_huecos(contrato)
    for n, h in enumerate(lista, start=1):
        print(f"{n}. {h['pregunta']}")
    if not lista:
        print("No encontré huecos evidentes.")
    return 0


def construir(args) -> int:
    from . import agente

    contrato = ficha.publico(_contrato(args.ficha, args.funcion))
    nombre, responder = agente.modelo(args.modelo)
    print(f"{nombre} escribe {contrato['funcion']}; Ejemplar prueba (máximo {agente.MAX_VUELTAS} vueltas)…")
    r = agente.construir(contrato, responder)
    for ll in r["llamadas"]:
        print(f"  vuelta {ll['vuelta']}: {ll['resumen']}")
        if ll.get("explicacion"):
            print(f"    Ejemplar explica: {ll['explicacion']}")
    salida = Path(args.salida or f"{contrato['funcion']}.py")
    salida.write_text(r["codigo"], encoding="utf-8")
    informe = r["informe"]
    print(f"Código: {salida} · {informe['aprobados']}/{informe['total']} casos")
    if args.certificado:
        cert = certificado.emitir_certificado(contrato, r["codigo"], informe)
        Path(args.certificado).write_text(cert["html"], encoding="utf-8")
        print(f"Certificado: {args.certificado}")
    return 0 if informe["aprobados"] == informe["total"] and not informe["problemas"] else 1


def servidor(args) -> int:
    if args.http:
        import uvicorn

        uvicorn.run("ejemplar.servidor:app", host="0.0.0.0", port=int(os.environ.get("PORT", args.puerto)))
    else:
        from .servidor import mcp

        mcp.run("stdio")
    return 0


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")  # emojis y tildes en la consola de Windows
    p = argparse.ArgumentParser(prog="ejemplar", description="Código verificado a partir de ejemplos.")
    sub = p.add_subparsers(dest="orden", required=True)

    pr = sub.add_parser("probar", help="prueba un archivo .py contra una ficha")
    pr.add_argument("ficha", help="ruta a la ficha (.md, .csv, .json) o id del banco, p. ej. iva")
    pr.add_argument("codigo", help="ruta al archivo .py")
    pr.add_argument("--funcion", help="firma, p. ej. 'sumar(a, b)', si la ficha CSV no la dice")
    pr.add_argument("--ocultos", action="store_true", help="incluye los casos ocultos del banco")
    pr.add_argument("--certificado", help="guarda el certificado (.html o .md)")
    pr.set_defaults(fn=probar)

    hu = sub.add_parser("huecos", help="lista las preguntas que faltan en una ficha")
    hu.add_argument("ficha")
    hu.add_argument("--funcion")
    hu.set_defaults(fn=preguntar)

    co = sub.add_parser("construir", help="un modelo escribe el código y Ejemplar lo prueba")
    co.add_argument("ficha")
    co.add_argument("--modelo", default="gemma3", help="gemma3 (local, gratis), gemini o un nombre exacto")
    co.add_argument("--funcion")
    co.add_argument("--salida", help="dónde guardar el .py (por defecto <funcion>.py)")
    co.add_argument("--certificado", help="guarda el certificado HTML")
    co.set_defaults(fn=construir)

    se = sub.add_parser("servidor", help="arranca el servidor MCP (stdio por defecto)")
    se.add_argument("--http", action="store_true", help="HTTP en vez de stdio")
    se.add_argument("--puerto", type=int, default=8000)
    se.set_defaults(fn=servidor)

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except (ficha.FichaInvalida, OSError, RuntimeError, httpx.HTTPError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
