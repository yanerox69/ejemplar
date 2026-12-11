"""Mide el modelo solo frente al mismo modelo con Ejemplar, puntuando con casos ocultos.

Uso: python -m ejemplar.medir --modelo gemma3 [--fichas iva,igtf]
Una ficha cuenta como resuelta si el código final pasa TODOS sus casos, visibles y ocultos.
Los ocultos nunca se enseñan al modelo ni a Ejemplar durante el ciclo.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import agente, ficha
from .aislado import probar

RESULTADOS = Path(__file__).resolve().parent.parent / "resultados"


def puntuar(contrato: dict, codigo: str) -> dict:
    informe = probar(contrato, codigo, incluir_ocultos=True)
    return {"aprobados": informe["aprobados"], "total": informe["total"],
            "resuelta": informe["aprobados"] == informe["total"] and not informe["problemas"]}


def medir_ficha(contrato: dict, responder: agente.Modelo) -> dict:
    visible = ficha.publico(contrato)  # el ciclo solo ve los casos visibles
    fila = {"id": contrato["id"], "titulo": contrato["titulo"]}
    for modo, con_ejemplar in (("solo_modelo", False), ("con_ejemplar", True)):
        inicio = time.monotonic()
        try:
            r = agente.construir(visible, responder, con_ejemplar=con_ejemplar)
            fila[modo] = {**puntuar(contrato, r["codigo"]), "vueltas": r["vueltas"],
                          "codigo": r["codigo"], "llamadas": r["llamadas"]}
        except Exception as e:  # un fallo del modelo (cuota, red) no tira la medición entera
            fila[modo] = {"error": f"{type(e).__name__}: {e}", "resuelta": False}
        fila[modo]["segundos"] = round(time.monotonic() - inicio, 1)
    return fila


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="ejemplar.medir")
    p.add_argument("--modelo", default="gemma3")
    p.add_argument("--fichas", help="ids separados por comas (por defecto, las 12)")
    p.add_argument("--continuar", action="store_true",
                   help="reutiliza la medición guardada y repite solo las fichas que dieron error")
    args = p.parse_args(argv)
    nombre, responder = agente.modelo(args.modelo)
    salida = RESULTADOS / f"medicion-{nombre.replace(':', '-')}.json"
    previas = {}
    if args.continuar and salida.exists():
        previas = {f["id"]: f for f in json.loads(salida.read_text(encoding="utf-8"))["fichas"]
                   if "error" not in f["solo_modelo"] and "error" not in f["con_ejemplar"]}
    ids = args.fichas.split(",") if args.fichas else [f["id"] for f in ficha.cargar_banco()]
    filas = []
    for id_ficha in ids:
        fila = previas.get(id_ficha) or medir_ficha(ficha.ficha_del_banco(id_ficha), responder)
        filas.append(fila)
        s, c = fila["solo_modelo"], fila["con_ejemplar"]
        print(f"{id_ficha:13} solo: {_celda(s):16} con Ejemplar: {_celda(c)}", flush=True)
    solo = sum(f["solo_modelo"]["resuelta"] for f in filas)
    con = sum(f["con_ejemplar"]["resuelta"] for f in filas)
    print(f"\n{nombre}: modelo solo {solo}/{len(filas)} · con Ejemplar {con}/{len(filas)}")
    RESULTADOS.mkdir(exist_ok=True)
    salida.write_text(json.dumps({
        "modelo": nombre, "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "solo_modelo": solo, "con_ejemplar": con, "total": len(filas), "fichas": filas,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado en {salida}")
    return 0


def _celda(r: dict) -> str:
    if "error" in r:
        return "ERROR"
    marca = "✅" if r["resuelta"] else "❌"
    return f"{marca} {r['aprobados']}/{r['total']} ({r.get('vueltas', 1)}v)"


if __name__ == "__main__":
    sys.exit(main())
