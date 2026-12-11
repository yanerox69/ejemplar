"""Busca casos que faltan en un contrato y los convierte en preguntas para el analista.

Solo reglas deterministas: no adivina la respuesta, pregunta.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from .ficha import ERROR

_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# números sueltos del texto que no son porcentajes ni "2 decimales": candidatos a límite de tramo
_NUMERO_EN_TEXTO = re.compile(r"(?<![\w.×*])(?<![×*] )(\d+(?:\.\d+)?)(?![\w.])(?!\s*(?:%|decimal))")
MAX_LIMITES = 6


def buscar_huecos(contrato: dict) -> list[dict]:
    """Devuelve [{tipo, parametro, pregunta, entrada}] con lo que los ejemplos no cubren."""
    casos = contrato["casos"]
    texto = contrato.get("texto", "")
    huecos: list[dict] = []
    fechas_vistas = False
    for p in contrato["parametros"]:
        valores = [c["entrada"].get(p) for c in casos]
        tipo = _tipo(valores)
        if tipo == "numero":
            huecos += _numericos(p, valores, texto)
        elif tipo == "texto":
            huecos += _textos(p, valores)
        elif tipo == "lista":
            huecos += _listas(p, valores)
        elif tipo == "fecha" and not fechas_vistas:  # una vez basta aunque haya dos fechas
            huecos += _fechas(p, valores)
            fechas_vistas = True
    huecos += _redondeo(contrato)
    if not any(c["salida"] == ERROR for c in casos) and "error" not in texto.lower():
        huecos.append(_hueco("error", None, "Ningún ejemplo dice qué hacer con una entrada no válida. "
                             "¿Debe dar error o devolver algo?"))
    return huecos


def _numericos(p: str, valores: list, texto: str) -> list[dict]:
    nums = [n for n in map(_numero, valores) if n is not None]
    enteros = all(isinstance(v, int) for v in valores if v is not None)
    como = (lambda n: int(n)) if enteros else str  # la entrada propuesta con el tipo de los ejemplos
    huecos = []
    if Decimal(0) not in nums:
        huecos.append(_hueco("cero", p, f"¿Qué debe dar cuando {p} es 0?", {p: como(0)}))
    if not any(n < 0 for n in nums) and "negativ" not in texto.lower():
        huecos.append(_hueco("negativo", p, f"¿Qué debe pasar si {p} es negativo, por ejemplo -1? "
                             "¿Error o un resultado?", {p: como(-1)}))
    vistos = set(nums)
    # solo límites dentro del rango de los ejemplos: así no confunde sustraendos o umbrales de la salida
    for limite in _limites_del_texto(texto)[:MAX_LIMITES]:
        if limite not in vistos and nums and min(nums) <= limite <= max(nums):
            huecos.append(_hueco("limite", p, f"El texto menciona {limite}. ¿Qué debe dar exactamente "
                                 f"con {p} = {limite}? Es un límite entre tramos.", {p: como(limite)}))
    return huecos


def _textos(p: str, valores: list) -> list[dict]:
    huecos = []
    if "" not in valores:
        huecos.append(_hueco("vacio", p, f"¿Qué debe pasar si {p} viene vacío?", {p: ""}))
    if not any(v != v.strip() for v in valores):
        huecos.append(_hueco("espacios", p, f"¿Y si {p} trae espacios al principio o al final?"))
    con_letras = [v for v in valores if v.upper() != v.lower()]
    if con_letras and (all(v == v.upper() for v in con_letras) or all(v == v.lower() for v in con_letras)):
        huecos.append(_hueco("mayusculas", p, f"Todos los ejemplos de {p} usan el mismo tipo de letra. "
                             "¿Mayúsculas y minúsculas valen igual?"))
    return huecos


def _listas(p: str, valores: list) -> list[dict]:
    if any(len(v) == 0 for v in valores):
        return []
    return [_hueco("vacio", p, f"¿Qué debe pasar si la lista {p} está vacía?", {p: []})]


def _fechas(p: str, valores: list) -> list[dict]:
    huecos = []
    if not any(v[5:] == "02-29" for v in valores):
        huecos.append(_hueco("bisiesto", p, f"¿Qué pasa si {p} es un 29 de febrero?", {p: "2028-02-29"}))
    if len({v[:4] for v in valores}) < 2:
        huecos.append(_hueco("cambio_anio", p, f"Todos los ejemplos de {p} son del mismo año. "
                             "¿Qué pasa al cruzar de un año a otro?"))
    return huecos


def _redondeo(contrato: dict) -> list[dict]:
    texto = contrato.get("texto", "").lower()
    salidas = [c["salida"] for c in contrato["casos"] if isinstance(c["salida"], str)]
    dos_decimales = any(re.fullmatch(r"-?\d+\.\d{2}", s) for s in salidas)
    if "redondeo" in texto or not dos_decimales:
        return []
    return [_hueco("redondeo", None, "Los resultados llevan 2 decimales pero la ficha no dice cómo "
                   "redondear. Con 0.125, ¿comercial (0.13) o bancario (0.12)?")]


def _limites_del_texto(texto: str) -> list[Decimal]:
    numeros = []
    for t in _NUMERO_EN_TEXTO.findall(texto):
        n = Decimal(t)
        if n not in numeros and n not in (0, 1):
            numeros.append(n)
    return numeros


def _tipo(valores: list) -> str:
    presentes = [v for v in valores if v is not None]
    if not presentes:
        return "otro"
    if all(isinstance(v, list) for v in presentes):
        return "lista"
    if all(isinstance(v, str) and _FECHA.match(v) for v in presentes):
        return "fecha"
    if all(_numero(v) is not None for v in presentes):
        return "numero"
    if all(isinstance(v, str) for v in presentes):
        return "texto"
    return "otro"


def _numero(v) -> Decimal | None:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        d = Decimal(str(v).strip())
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _hueco(tipo: str, parametro: str | None, pregunta: str, entrada: dict | None = None) -> dict:
    return {"tipo": tipo, "parametro": parametro, "pregunta": pregunta, "entrada": entrada}
