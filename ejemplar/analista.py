"""Simula al analista que responde las preguntas de buscar_huecos.

En la vida real el analista contesta "con 9 unidades, 90.00". Para medir, su conocimiento
de la regla es la solución de referencia: se ejecuta en el entorno aislado sobre las
entradas que propone cada pregunta, y las respuestas pasan a ser ejemplos nuevos.
"""

from __future__ import annotations

import json

from .aislado import ejecutar
from .ficha import ERROR
from .huecos import buscar_huecos


def clave(entrada: dict) -> str:
    return json.dumps(entrada, sort_keys=True, ensure_ascii=False)


def responder_huecos(contrato: dict, regla: str) -> list[dict]:
    """Casos nuevos {entrada, salida, pregunta} para las preguntas que traen una entrada concreta."""
    base = contrato["casos"][0]["entrada"]  # el resto de parámetros, como en el primer ejemplo
    vistos = {clave(c["entrada"]) for c in contrato["casos"]}
    preguntas = []
    for h in buscar_huecos(contrato):
        if h["entrada"] is None:
            continue  # preguntas abiertas (redondeo, mayúsculas…): no tienen una entrada que probar
        entrada = {**base, **h["entrada"]}
        if clave(entrada) not in vistos:
            vistos.add(clave(entrada))
            preguntas.append((h["pregunta"], entrada))
    if not preguntas:
        return []
    salida = ejecutar(regla, contrato["funcion"], contrato["parametros"], [e for _, e in preguntas])
    if "fatal" in salida:
        raise RuntimeError(f"La regla de referencia falló: {salida['fatal']}")
    return [{"entrada": e, "salida": ERROR if r["lanzo"] else r["valor"], "pregunta": p}
            for (p, e), r in zip(preguntas, salida["resultados"])]


def ampliar(contrato: dict, respuestas: list[dict]) -> dict:
    """El contrato con las respuestas del analista como ejemplos visibles."""
    nuevos = [{"entrada": r["entrada"], "salida": r["salida"]} for r in respuestas]
    return {**contrato, "casos": contrato["casos"] + nuevos}
