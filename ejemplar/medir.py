"""Mide tres modos con el mismo modelo, puntuando con casos ocultos:

- solo_modelo: una respuesta, sin ayuda;
- con_ejemplar: Ejemplar prueba, explica y devuelve los fallos (máximo 3 vueltas);
- con_analista: además, el analista responde las preguntas de buscar_huecos
  (simulado con la solución de referencia) y sus respuestas pasan a ser ejemplos.

Uso: python -m ejemplar.medir --modelo gemma3 [--fichas iva,igtf] [--repeticiones 3]
Una ficha cuenta como resuelta si el código final pasa TODOS sus casos ocultos y visibles.
Los ocultos nunca se enseñan al modelo ni a Ejemplar. En con_analista se descuentan los
ocultos que el analista ya respondió, para no puntuar dos veces lo que él dio.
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
from .analista import ampliar, clave, responder_huecos
from .referencia import SOLUCIONES

RESULTADOS = Path(__file__).resolve().parent.parent / "resultados"
MODOS = ("solo_modelo", "con_ejemplar", "con_analista")


def puntuar(contrato: dict, codigo: str, excluir: set[str] = frozenset()) -> dict:
    ocultos = [c for c in contrato["ocultos"] if clave(c["entrada"]) not in excluir]
    informe = probar({**contrato, "ocultos": ocultos}, codigo, incluir_ocultos=True)
    return {"aprobados": informe["aprobados"], "total": informe["total"],
            "resuelta": informe["aprobados"] == informe["total"] and not informe["problemas"]}


def _una(contrato: dict, visible: dict, responder: agente.Modelo, modo: str, respuestas: list) -> dict:
    inicio = time.monotonic()
    try:
        if modo == "con_analista":
            r = agente.construir(ampliar(visible, respuestas), responder, con_ejemplar=True)
            excluir = {clave(x["entrada"]) for x in respuestas}
        else:
            r = agente.construir(visible, responder, con_ejemplar=modo != "solo_modelo")
            excluir = set()
        fila = {**puntuar(contrato, r["codigo"], excluir), "vueltas": r["vueltas"],
                "codigo": r["codigo"], "llamadas": r["llamadas"]}
    except Exception as e:  # un fallo del modelo (cuota, red) no tira la medición entera
        fila = {"error": f"{type(e).__name__}: {e}", "resuelta": False}
    return {**fila, "segundos": round(time.monotonic() - inicio, 1)}


def medir_ficha(contrato: dict, responder: agente.Modelo, repeticiones: int = 1,
                modos: tuple[str, ...] = MODOS) -> dict:
    visible = ficha.publico(contrato)  # el ciclo solo ve los casos visibles
    respuestas = responder_huecos(visible, SOLUCIONES[contrato["id"]]) if "con_analista" in modos else []
    fila = {"id": contrato["id"], "titulo": contrato["titulo"],
            "respuestas_analista": [{"pregunta": r["pregunta"], "entrada": r["entrada"],
                                     "salida": r["salida"]} for r in respuestas]}
    for modo in modos:
        intentos = [_una(contrato, visible, responder, modo, respuestas) for _ in range(repeticiones)]
        validos = [i for i in intentos if "error" not in i]
        fila[modo] = {"intentos": intentos, "resueltas": sum(i["resuelta"] for i in validos),
                      "validos": len(validos)}
    return fila


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="ejemplar.medir")
    p.add_argument("--modelo", default="gemma3")
    p.add_argument("--fichas", help="ids separados por comas (por defecto, las 12)")
    p.add_argument("--repeticiones", type=int, default=1)
    p.add_argument("--temperatura", type=float,
                   help="por defecto 0 con 1 repetición y 0.7 con varias (si no, repetir no mide nada)")
    p.add_argument("--continuar", action="store_true",
                   help="reutiliza la medición guardada y repite solo las fichas con algún error")
    args = p.parse_args(argv)
    temperatura = args.temperatura if args.temperatura is not None else (0.7 if args.repeticiones > 1 else 0)
    nombre, responder = agente.modelo(args.modelo, temperatura)
    salida = RESULTADOS / f"medicion-{nombre.replace(':', '-')}.json"
    previas = {}
    if args.continuar and salida.exists():
        previas = {f["id"]: f for f in json.loads(salida.read_text(encoding="utf-8"))["fichas"]
                   if _completa(f)}
    ids = args.fichas.split(",") if args.fichas else [f["id"] for f in ficha.cargar_banco()]
    filas = []
    for id_ficha in ids:
        fila = previas.get(id_ficha) or medir_ficha(ficha.ficha_del_banco(id_ficha), responder,
                                                    args.repeticiones)
        filas.append(fila)
        print(f"{id_ficha:13} " + "  ".join(f"{m}: {_celda(fila[m])}" for m in MODOS), flush=True)
    resumen = {m: sum(f[m]["resueltas"] for f in filas) for m in MODOS}
    intentos = len(filas) * args.repeticiones
    print(f"\n{nombre} (temperatura {temperatura}, {args.repeticiones} repeticiones): " +
          " · ".join(f"{m} {resumen[m]}/{intentos}" for m in MODOS))
    RESULTADOS.mkdir(exist_ok=True)
    salida.write_text(json.dumps({
        "modelo": nombre, "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "temperatura": temperatura, "repeticiones": args.repeticiones, "fichas_total": len(filas),
        "resueltas": resumen, "intentos": intentos, "fichas": filas,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado en {salida}")
    return 0


def _completa(fila: dict) -> bool:
    """Fila guardada con los tres modos y sin errores (las del formato antiguo se repiten)."""
    return all("intentos" in fila.get(m, {}) and fila[m]["validos"] == len(fila[m]["intentos"])
               for m in MODOS)


def _celda(r: dict) -> str:
    errores = len(r["intentos"]) - r["validos"]
    return f"{r['resueltas']}/{len(r['intentos'])}" + (f" ({errores} err)" if errores else "")


if __name__ == "__main__":
    sys.exit(main())
