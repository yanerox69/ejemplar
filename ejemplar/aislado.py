"""Ejecuta el código de un agente contra los casos de un contrato, con límites.

Aislamiento para demo, no para código hostil:
1. revisión estática (AST) con lista blanca de módulos;
2. subproceso `python -I` en carpeta temporal y entorno vacío (no hereda claves);
3. 5 s de tiempo; en Linux además 256 MB de memoria y CPU limitada con `resource`;
4. salida JSON por stdout, como mucho 64 KB.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .ficha import ERROR

MODULOS_PERMITIDOS = frozenset({"decimal", "datetime", "math", "re", "json", "statistics"})
NOMBRES_PROHIBIDOS = frozenset({
    "open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars",
    "getattr", "setattr", "delattr", "input", "breakpoint", "help", "exit", "quit",
    "memoryview", "__builtins__", "os", "subprocess", "socket", "sys",
})
SEGUNDOS = 5
MEMORIA_BYTES = 256 * 1024 * 1024
SALIDA_MAX = 64 * 1024
CORREDOR = Path(__file__).with_name("_corredor.py")


def revisar(codigo: str) -> list[str]:
    """Devuelve los problemas de seguridad del código, en español. Vacío = se puede ejecutar."""
    try:
        arbol = ast.parse(codigo)
    except SyntaxError as e:
        return [f"El código tiene un error de sintaxis en la línea {e.lineno}: {e.msg}."]
    problemas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            modulos = [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            modulos = [nodo.module or ""] if nodo.level == 0 else ["(import relativo)"]
        else:
            modulos = []
        for m in modulos:
            if m.split(".")[0] not in MODULOS_PERMITIDOS:
                problemas.append(f"Línea {nodo.lineno}: el módulo '{m}' no está permitido "
                                 f"(solo {', '.join(sorted(MODULOS_PERMITIDOS))}).")
        if isinstance(nodo, ast.Name) and nodo.id in NOMBRES_PROHIBIDOS:
            problemas.append(f"Línea {nodo.lineno}: '{nodo.id}' no está permitido.")
        if isinstance(nodo, ast.Attribute) and nodo.attr.startswith("__"):
            problemas.append(f"Línea {nodo.lineno}: el atributo '{nodo.attr}' no está permitido.")
    return problemas


def probar(contrato: dict, codigo: str, incluir_ocultos: bool = False) -> dict:
    """Ejecuta `codigo` contra los casos del contrato y dice qué pasó en cada uno."""
    casos = contrato["casos"] + (contrato["ocultos"] if incluir_ocultos else [])
    problemas = revisar(codigo)
    if problemas:
        return _informe(casos, [{"lanzo": True, "excepcion": "Código rechazado"}] * len(casos),
                        problemas)
    salida = ejecutar(codigo, contrato["funcion"], contrato["parametros"],
                      [c["entrada"] for c in casos])
    if "fatal" in salida:
        return _informe(casos, [{"lanzo": True, "excepcion": salida["fatal"]}] * len(casos),
                        [salida["fatal"]])
    return _informe(casos, salida["resultados"], [])


def ejecutar(codigo: str, funcion: str, parametros: list[str], entradas: list[dict]) -> dict:
    """Corre el código en un subproceso con límites. Devuelve {resultados} o {fatal}."""
    datos = json.dumps({"codigo": codigo, "funcion": funcion,
                        "parametros": parametros, "entradas": entradas})
    with tempfile.TemporaryDirectory(prefix="ejemplar-") as carpeta:
        try:
            proc = subprocess.run(
                # -X utf8: -I ignora PYTHONIOENCODING y Windows usaría cp1252 con las tildes
                [sys.executable, "-I", "-X", "utf8", str(CORREDOR)], input=datos, capture_output=True,
                text=True, encoding="utf-8", cwd=carpeta, env=_entorno_vacio(),
                timeout=SEGUNDOS, preexec_fn=_limites if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return {"fatal": f"El código tardó más de {SEGUNDOS} s (¿un bucle infinito?)."}
    if len(proc.stdout) > SALIDA_MAX:
        return {"fatal": "El código produjo demasiada salida (más de 64 KB)."}
    try:
        # el código del agente puede imprimir: la respuesta del corredor es la última línea
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        error = proc.stderr.strip().splitlines()[-1:] or ["sin detalle"]
        return {"fatal": f"El código terminó de forma inesperada: {error[0]}"}


def coincide(esperado, resultado: dict) -> bool:
    if esperado == ERROR:
        return resultado["lanzo"]
    return not resultado["lanzo"] and _igual(esperado, resultado["valor"])


def _igual(esperado, obtenido) -> bool:
    if isinstance(esperado, dict):
        return (isinstance(obtenido, dict) and esperado.keys() == obtenido.keys()
                and all(_igual(esperado[k], obtenido[k]) for k in esperado))
    if isinstance(esperado, list):
        return (isinstance(obtenido, list) and len(esperado) == len(obtenido)
                and all(_igual(e, o) for e, o in zip(esperado, obtenido)))
    a, b = _numero(esperado), _numero(obtenido)
    if a is not None and b is not None:
        return a == b  # 16.0 vale por "16.00", pero 0.49 no vale por "0.50"
    return esperado == obtenido


def _numero(v) -> Decimal | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return Decimal(repr(v))
    if isinstance(v, str):
        try:
            d = Decimal(v.strip())
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def _informe(casos: list[dict], resultados: list[dict], problemas: list[str]) -> dict:
    filas = []
    for caso, res in zip(casos, resultados):
        filas.append({
            "entrada": caso["entrada"],
            "esperado": caso["salida"],
            "obtenido": ERROR if res["lanzo"] else res["valor"],
            "excepcion": res.get("excepcion"),
            "ok": not problemas and coincide(caso["salida"], res),
        })
    aprobados = sum(f["ok"] for f in filas)
    return {"motor": "local", "proveedor": None, "problemas": problemas,
            "casos": filas, "aprobados": aprobados, "total": len(filas)}


def _entorno_vacio() -> dict:
    # Windows necesita SYSTEMROOT para arrancar Python; nada más se hereda.
    return {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}


def _limites() -> None:
    import resource  # solo existe en Unix

    resource.setrlimit(resource.RLIMIT_AS, (MEMORIA_BYTES, MEMORIA_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (SEGUNDOS, SEGUNDOS))
