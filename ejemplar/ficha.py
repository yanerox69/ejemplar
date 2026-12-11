"""Lee una ficha (Markdown, CSV o JSON del banco) y la convierte en contrato.

Contrato = dict con: id, titulo, funcion (nombre), parametros, texto,
casos (los ejemplos que ve el agente), ocultos (solo para puntuar) y
contradicciones (entradas repetidas con salidas distintas).
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

BANCO = Path(__file__).resolve().parent.parent / "banco" / "fichas.json"
ERROR = {"error": True}

_FIRMA = re.compile(r"^\s*(?:funci[oó]n|function)\s*:\s*`?([A-Za-z_]\w*)\s*\(([^)]*)\)", re.I | re.M)
_ENTERO = re.compile(r"^-?\d+$")


class FichaInvalida(ValueError):
    """La ficha no se puede convertir en contrato."""


def cargar_banco(ruta: Path = BANCO) -> list[dict]:
    return json.loads(ruta.read_text(encoding="utf-8"))["fichas"]


def ficha_del_banco(id_ficha: str, ruta: Path = BANCO) -> dict:
    for ficha in cargar_banco(ruta):
        if ficha["id"] == id_ficha:
            return desde_json(ficha)
    raise FichaInvalida(f"No hay ninguna ficha con id '{id_ficha}' en el banco.")


def leer_ficha(texto: str, funcion: str | None = None) -> dict:
    """Detecta el formato y devuelve el contrato."""
    texto = texto.strip()
    if not texto:
        raise FichaInvalida("La ficha está vacía.")
    if texto.startswith("{"):
        try:
            return desde_json(json.loads(texto))
        except json.JSONDecodeError as e:
            raise FichaInvalida(f"El JSON de la ficha no es válido: {e}") from e
    if re.search(r"^\s*\|.*\|\s*$", texto, re.M):
        return desde_markdown(texto)
    return desde_csv(texto, funcion)


def desde_json(ficha: dict) -> dict:
    if "funcion" not in ficha or "ejemplos" not in ficha:
        raise FichaInvalida("La ficha JSON necesita 'funcion' y 'ejemplos'.")
    nombre, parametros = _firma(ficha["funcion"])
    casos = [_caso(c["entrada"], c["salida"]) for c in ficha["ejemplos"]]
    ocultos = [_caso(c["entrada"], c["salida"]) for c in ficha.get("ocultos", [])]
    return _contrato(ficha.get("id", nombre), ficha.get("titulo", nombre), nombre,
                     parametros, ficha.get("texto_analista", ""), casos, ocultos)


def desde_markdown(texto: str) -> dict:
    lineas = texto.splitlines()
    titulo = next((l.lstrip("#").strip() for l in lineas if l.startswith("#")), "")
    m = _FIRMA.search(texto)
    nombre, parametros = (m.group(1), _params(m.group(2))) if m else (None, None)
    filas = [l.strip() for l in lineas if l.strip().startswith("|")]
    filas = [f for f in filas if not re.fullmatch(r"\|[\s:|-]+\|", f)]  # quita la línea ---
    if len(filas) < 2:
        raise FichaInvalida("La tabla necesita una cabecera y al menos un ejemplo.")
    tabla = [[c.strip() for c in f.strip("|").split("|")] for f in filas]
    prosa = [l for l in lineas if l.strip() and not l.startswith("#")
             and not l.strip().startswith("|") and not _FIRMA.match(l)]
    contrato = _desde_tabla(tabla, nombre, parametros)
    return {**contrato, "titulo": titulo or contrato["funcion"], "texto": " ".join(prosa).strip()}


def desde_csv(texto: str, funcion: str | None = None) -> dict:
    tabla = [fila for fila in csv.reader(io.StringIO(texto)) if any(c.strip() for c in fila)]
    if len(tabla) < 2:
        raise FichaInvalida("No reconozco la ficha: usa una tabla Markdown, CSV con cabecera o JSON.")
    nombre, parametros = _firma(funcion) if funcion else (None, None)
    return _desde_tabla([[c.strip() for c in f] for f in tabla], nombre, parametros)


def _desde_tabla(tabla: list[list[str]], nombre: str | None, parametros: list[str] | None) -> dict:
    cabecera, filas = tabla[0], tabla[1:]
    if parametros is None:
        parametros = cabecera[:-1]
    faltan = [p for p in parametros if p not in cabecera]
    if faltan:
        raise FichaInvalida(f"La tabla no tiene columna para: {', '.join(faltan)}.")
    salidas = [c for c in cabecera if c not in parametros]
    if not salidas:
        raise FichaInvalida("La tabla necesita al menos una columna de salida.")
    casos = []
    for n, fila in enumerate(filas, start=2):
        if len(fila) != len(cabecera):
            raise FichaInvalida(f"La fila {n} tiene {len(fila)} columnas y la cabecera {len(cabecera)}.")
        valores = dict(zip(cabecera, (_valor(c) for c in fila)))
        entrada = {p: valores[p] for p in parametros}
        if any(valores[s] == ERROR for s in salidas):
            salida = ERROR
        elif len(salidas) == 1:
            salida = valores[salidas[0]]
        else:
            salida = {s: valores[s] for s in salidas}
        casos.append(_caso(entrada, salida))
    nombre = nombre or "funcion"
    return _contrato(nombre, nombre, nombre, parametros, "", casos, [])


def _contrato(id_, titulo, nombre, parametros, texto, casos, ocultos) -> dict:
    return {"id": id_, "titulo": titulo, "funcion": nombre, "parametros": parametros,
            "texto": texto, "casos": casos, "ocultos": ocultos,
            "contradicciones": contradicciones(casos + ocultos)}


def publico(contrato: dict) -> dict:
    """El contrato que ve el agente: sin casos ocultos."""
    return {k: v for k, v in contrato.items() if k != "ocultos"}


def validar(contrato) -> dict:
    """Valida un contrato que llega de fuera (agente, API) y lo devuelve normalizado y sin ocultos."""
    if not isinstance(contrato, dict):
        raise FichaInvalida("El contrato debe ser un objeto: usa lo que devuelve leer_ficha.")
    nombre, parametros = contrato.get("funcion"), contrato.get("parametros")
    if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z_]\w*", nombre):
        raise FichaInvalida("El contrato necesita 'funcion' con un nombre válido.")
    if not isinstance(parametros, list) or not all(isinstance(p, str) for p in parametros):
        raise FichaInvalida("El contrato necesita 'parametros' como lista de nombres.")
    casos = contrato.get("casos")
    if not isinstance(casos, list) or not casos:
        raise FichaInvalida("El contrato necesita al menos un caso en 'casos'.")
    casos = [_caso(c.get("entrada") if isinstance(c, dict) else None,
                   c.get("salida") if isinstance(c, dict) else None) for c in casos]
    texto = contrato.get("texto") if isinstance(contrato.get("texto"), str) else ""
    titulo = contrato.get("titulo") if isinstance(contrato.get("titulo"), str) else nombre
    return publico(_contrato(contrato.get("id", nombre), titulo, nombre, parametros, texto, casos, []))


def contradicciones(casos: list[dict]) -> list[str]:
    vistos: dict[str, tuple[int, object]] = {}
    avisos = []
    for i, caso in enumerate(casos, start=1):
        clave = json.dumps(caso["entrada"], sort_keys=True)
        if clave in vistos and vistos[clave][1] != caso["salida"]:
            avisos.append(f"Los ejemplos {vistos[clave][0]} y {i} piden cosas distintas "
                          f"para la misma entrada {caso['entrada']}.")
        vistos.setdefault(clave, (i, caso["salida"]))
    return avisos


def _caso(entrada: dict, salida) -> dict:
    if not isinstance(entrada, dict):
        raise FichaInvalida("Cada entrada debe ser un objeto con un valor por parámetro.")
    return {"entrada": entrada, "salida": salida}


def _firma(texto: str) -> tuple[str, list[str]]:
    m = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*\(([^)]*)\)\s*", texto)
    if not m:
        raise FichaInvalida(f"No entiendo la firma '{texto}'. Escríbela como nombre(a, b).")
    return m.group(1), _params(m.group(2))


def _params(texto: str) -> list[str]:
    return [p.strip() for p in texto.split(",") if p.strip()]


def _valor(celda: str):
    """Celda → valor. Enteros a int; decimales quedan como texto (no pierden precisión)."""
    c = celda.strip().strip("`")
    if c.lower() in ("error", "err"):
        return ERROR
    if _ENTERO.match(c):
        return int(c)
    if c[:1] in "[{":
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            pass
    if len(c) >= 2 and c[0] == c[-1] and c[0] in "'\"":
        return c[1:-1]
    return c
