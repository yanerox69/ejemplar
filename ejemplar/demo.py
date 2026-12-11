"""Respuesta de /api/demo: el modelo solo frente al mismo modelo con Ejemplar, y el certificado.

Uso para guardar ejemplos en caché (GET /api/ejemplos):
    python -m ejemplar.demo --modelo gemini --fichas igtf,notas,descuento
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import agente, ficha
from .certificado import emitir_certificado
from .huecos import buscar_huecos
from .medir import puntuar

EJEMPLOS = Path(__file__).resolve().parent.parent / "resultados" / "ejemplos.json"


def respuesta_demo(contrato: dict, responder: agente.Modelo, nombre_modelo: str) -> dict:
    visible = ficha.publico(contrato)
    solo = agente.construir(visible, responder, con_ejemplar=False)
    con = agente.construir(visible, responder, con_ejemplar=True)
    salida = {
        "funcion": f"{visible['funcion']}({', '.join(visible['parametros'])})",
        "titulo": visible["titulo"],
        "modelo": nombre_modelo,
        "contradicciones": visible["contradicciones"],
        "huecos": [h["pregunta"] for h in buscar_huecos(visible)],
        "solo_modelo": _parte(solo),
        "con_ejemplar": {**_parte(con), "vueltas": con["vueltas"], "llamadas": con["llamadas"]},
        "certificado_html": emitir_certificado(visible, con["codigo"], con["informe"])["html"],
    }
    if contrato.get("ocultos"):  # fichas del banco: puntuación con casos que nadie vio
        salida["solo_modelo"]["ocultos"] = puntuar(contrato, solo["codigo"])
        salida["con_ejemplar"]["ocultos"] = puntuar(contrato, con["codigo"])
    return salida


def _parte(r: dict) -> dict:
    i = r["informe"]
    return {"codigo": r["codigo"], "casos": i["casos"], "aprobados": i["aprobados"],
            "total": i["total"], "resumen": i["resumen"]}


def ejemplos_guardados() -> list[dict]:
    return json.loads(EJEMPLOS.read_text(encoding="utf-8")) if EJEMPLOS.exists() else []


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="ejemplar.demo")
    p.add_argument("--modelo", default="gemini")
    p.add_argument("--fichas", default="igtf,notas,descuento")
    args = p.parse_args(argv)
    nombre, responder = agente.modelo(args.modelo)
    guardados = []
    for id_ficha in args.fichas.split(","):
        r = respuesta_demo(ficha.ficha_del_banco(id_ficha), responder, nombre)
        guardados.append({"id_banco": id_ficha, **r})
        print(f"{id_ficha}: solo {r['solo_modelo']['aprobados']}/{r['solo_modelo']['total']} · "
              f"con Ejemplar {r['con_ejemplar']['aprobados']}/{r['con_ejemplar']['total']}")
    EJEMPLOS.parent.mkdir(exist_ok=True)
    EJEMPLOS.write_text(json.dumps(guardados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado en {EJEMPLOS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
