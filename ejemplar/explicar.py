"""Explica en español llano por qué falló cada caso, con un catálogo de fallos típicos."""

from __future__ import annotations

import json
import re
from decimal import Decimal

from .aislado import _numero
from .ficha import ERROR

PISTA_REDONDEO = ("Usa Decimal con ROUND_HALF_UP: "
                  "Decimal(x).quantize(Decimal('0.01'), ROUND_HALF_UP).")


def explicar_fallos(informe: dict, codigo: str = "") -> dict:
    """Devuelve el informe con 'explicacion' en cada caso fallido y un 'resumen' general."""
    casos = [{**c, "explicacion": None if c["ok"] else explicar_caso(c, codigo)}
             for c in informe["casos"]]
    resumen = list(informe["problemas"])
    fallos = [c for c in casos if not c["ok"]]
    if not resumen and fallos:
        tipos = sorted({_tipo(c, codigo) for c in fallos})
        resumen.append(f"{len(fallos)} de {len(casos)} casos fallan. Causas probables: {', '.join(tipos)}.")
    elif not fallos:
        resumen.append(f"Los {len(casos)} casos pasan.")
    return {**informe, "casos": casos, "resumen": resumen}


def explicar_caso(caso: dict, codigo: str = "") -> str:
    entrada, esperado, obtenido = _txt(caso["entrada"]), caso["esperado"], caso["obtenido"]
    base = f"Para {entrada} esperabas {_txt(esperado)} y salió {_txt(obtenido)}."
    tipo = _tipo(caso, codigo)
    if tipo == "falta validar":
        if re.search(r"\bexcept\b", codigo):
            return (f"Para {entrada} esperabas un error y el código devolvió {_txt(obtenido)}. "
                    "Tu try/except captura el error y lo convierte en un valor: quita el try/except "
                    "y deja que el raise ValueError salga de la función.")
        return (f"Para {entrada} esperabas un error y el código devolvió {_txt(obtenido)}. "
                "Falta validar la entrada (por ejemplo, negativos, ceros o formato) y lanzar un error.")
    if tipo == "error inesperado":
        excepcion = caso.get("excepcion") or "sin detalle"
        return (f"Para {entrada} esperabas {_txt(esperado)} pero el código lanzó un error: "
                f"{excepcion}.{_pista_excepcion(excepcion)}")
    if tipo == "redondeo":
        detalle = ("round() de Python redondea los .5 hacia el número par (redondeo bancario) "
                   "y float no guarda bien los decimales: 16.5 × 0.03 da 0.49499…")
        return f"{base} Es un fallo de redondeo: {detalle}. {PISTA_REDONDEO}"
    if tipo == "mayusculas":
        return f"{base} Solo cambian mayúsculas y minúsculas: normaliza el texto con .upper() o .lower()."
    if tipo == "regla o tramo":
        return (f"{base} Revisa la regla para esta entrada: ¿hay un caso especial que no tratas "
                "(una moneda, una categoría) o un límite entre tramos mal puesto (< donde la ficha "
                "dice 'hasta', que incluye el límite)?")
    if tipo == "tipo de dato":
        return f"{base} El valor parece correcto pero con otro tipo o formato: revisa si devuelves texto, número o lista."
    return base


PISTAS_EXCEPCION = [
    ("'decimal.Decimal' and 'float'", "No mezcles Decimal con float: escribe Decimal('0.16') en vez de 0.16."),
    ("'float' and 'decimal.Decimal'", "No mezcles Decimal con float: escribe Decimal('0.16') en vez de 0.16."),
    ("InvalidOperation", "Decimal no pudo leer el valor: comprueba que conviertes el texto con Decimal(str) "
                         "y que no lo pasas ya formateado."),
    ("NameError", "Usas un nombre que no existe: ¿falta un import (decimal, datetime, re…)?"),
    ("can't multiply sequence", "Los números llegan como texto: conviértelos con Decimal(texto) antes de operar."),
    ("unsupported operand type(s) for", "Los números llegan como texto: conviértelos con Decimal(texto) antes de operar."),
    ("AttributeError", "Llamas a un método que ese tipo de dato no tiene: revisa de qué tipo es cada valor."),
    ("ValueError", "Tu validación rechaza una entrada que los ejemplos dan por buena: "
                   "relaja la condición que lanza este error."),
]


def _pista_excepcion(excepcion: str) -> str:
    return next((f" {pista}" for clave, pista in PISTAS_EXCEPCION if clave in excepcion), "")


def _tipo(caso: dict, codigo: str) -> str:
    esperado, obtenido = caso["esperado"], caso["obtenido"]
    if esperado == ERROR:
        return "falta validar"
    if obtenido == ERROR:
        return "error inesperado"
    a, b = _numero(esperado), _numero(obtenido)
    if a is not None and b is not None:
        diferencia = abs(a - b)
        paso = Decimal(1).scaleb(a.as_tuple().exponent) if a.as_tuple().exponent < 0 else Decimal(1)
        if diferencia <= paso and (re.search(r"\bround\(|\bfloat\(", codigo) or diferencia == paso):
            return "redondeo"
        return "regla o tramo"
    if isinstance(esperado, str) and isinstance(obtenido, str) and esperado.lower() == obtenido.lower():
        return "mayusculas"
    if _txt(esperado) == _txt(obtenido) or str(esperado) == str(obtenido):
        return "tipo de dato"
    if isinstance(esperado, dict) and isinstance(obtenido, dict):
        return _tipo_dict(esperado, obtenido, codigo)
    return "resultado distinto"


def _tipo_dict(esperado: dict, obtenido: dict, codigo: str) -> str:
    for k in esperado:
        if k in obtenido and esperado[k] != obtenido[k]:
            return _tipo({"esperado": esperado[k], "obtenido": obtenido[k]}, codigo)
    return "resultado distinto"


def _txt(v) -> str:
    if v == ERROR:
        return "un error"
    return json.dumps(v, ensure_ascii=False)
