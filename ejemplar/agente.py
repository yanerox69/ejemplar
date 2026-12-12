"""Agente de referencia: un modelo escribe el código y Ejemplar dirige el ciclo.

El modelo no necesita saber llamar herramientas (gemma3:4b no puede): Ejemplar prueba,
explica los fallos y se los devuelve en el siguiente mensaje, como máximo 3 vueltas.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Callable

import httpx

from .aislado import MODULOS_PERMITIDOS, probar
from .explicar import explicar_fallos
from .ficha import ERROR

Mensajes = list[dict]
Modelo = Callable[[Mensajes], str]

# gemini-3.5-flash: la cuota gratuita diaria de gemini-flash-latest se agotó el 11 dic midiendo
ALIAS = {"gemma3": "gemma3:4b", "gemma": "gemma3:4b", "gemini": "gemini-3.5-flash"}
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
SEGUNDOS_MODELO = 300  # gemma en CPU tarda ~45 s solo en cargar
MAX_VUELTAS = 3
MAX_LINEAS = 6
ESPERAS_GEMINI = (15, 30, 60)  # segundos entre reintentos

SISTEMA = (
    "Eres un programador de Python cuidadoso. Escribes una sola función que cumple "
    "exactamente los ejemplos del analista. Responde solo con un bloque ```python```."
)


def modelo(nombre: str, temperatura: float = 0) -> tuple[str, Modelo]:
    """'gemma3', 'gemini' o un nombre exacto de Ollama/Gemini → (nombre, función que responde)."""
    nombre = ALIAS.get(nombre, nombre)
    if nombre.startswith("gemini"):
        return nombre, lambda m: _gemini(nombre, m, temperatura)
    return nombre, lambda m: _ollama(nombre, m, temperatura)


def _ollama(nombre: str, mensajes: Mensajes, temperatura: float = 0) -> str:
    r = httpx.post(f"{OLLAMA_URL}/api/chat", timeout=SEGUNDOS_MODELO, json={
        "model": nombre, "stream": False, "options": {"temperature": temperatura},
        "messages": [{"role": "system", "content": SISTEMA}, *mensajes]})
    r.raise_for_status()
    return r.json()["message"]["content"]


def _gemini(nombre: str, mensajes: Mensajes, temperatura: float = 0) -> str:
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        raise RuntimeError("Falta GEMINI_API_KEY en el entorno (o usa --modelo gemma3, sin clave).")
    cuerpo = {
        "systemInstruction": {"parts": [{"text": SISTEMA}]},
        "generationConfig": {"temperature": temperatura},
        "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                      "parts": [{"text": m["content"]}]} for m in mensajes]}
    for espera in (*ESPERAS_GEMINI, None):
        r = httpx.post(GEMINI_URL.format(nombre), timeout=SEGUNDOS_MODELO,
                       headers={"x-goog-api-key": clave}, json=cuerpo)
        if r.status_code not in (429, 500, 503) or espera is None:
            break
        time.sleep(float(r.headers.get("retry-after", espera)))  # cuota por minuto o servidor saturado
    r.raise_for_status()
    partes = r.json()["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in partes)


def extraer_codigo(respuesta: str) -> str:
    bloques = re.findall(r"```(?:python|py)?\s*\n(.*?)```", respuesta, re.S)
    return max(bloques, key=len).strip() + "\n" if bloques else respuesta.strip() + "\n"


def enunciado(contrato: dict) -> str:
    ejemplos = "\n".join(
        f"- {json.dumps(c['entrada'], ensure_ascii=False)} → "
        f"{'lanza un error (raise ValueError)' if c['salida'] == ERROR else json.dumps(c['salida'], ensure_ascii=False)}"
        for c in contrato["casos"])
    texto = (
        f"Escribe la función `{contrato['funcion']}({', '.join(contrato['parametros'])})`.\n\n"
        f"Lo que pide el analista: {contrato.get('texto') or '(solo los ejemplos)'}\n\n"
        f"Ejemplos (los argumentos se pasan en este orden; los decimales llegan como texto):\n{ejemplos}\n\n"
        f"Solo puedes importar: {', '.join(sorted(MODULOS_PERMITIDOS))}. "
        "Devuelve los valores con el mismo tipo y formato que en los ejemplos. "
        "Si la entrada no es válida, lanza ValueError y no lo captures dentro de la función."
    )
    # Las preguntas de buscar_huecos son para el analista: sin humano que responda,
    # un modelo pequeño las toma como reglas (gemma rechazó "USD" por una pregunta sobre mayúsculas).
    return texto


def construir(contrato: dict, responder: Modelo, con_ejemplar: bool = True,
              vueltas: int = MAX_VUELTAS) -> dict:
    """Pide el código al modelo; con Ejemplar lo prueba y le devuelve los fallos explicados."""
    mensajes: Mensajes = [{"role": "user", "content": enunciado(contrato)}]
    llamadas, codigo, informe = [], "", None
    for vuelta in range(1, (vueltas if con_ejemplar else 1) + 1):
        respuesta = responder(mensajes)
        anterior, codigo = codigo, extraer_codigo(respuesta)
        informe = explicar_fallos(probar(contrato, codigo), codigo)
        fallo = next((c["explicacion"] for c in informe["casos"] if c["explicacion"]), None)
        llamadas.append({"vuelta": vuelta, "herramienta": "probar_codigo",
                         "resumen": f"{informe['aprobados']}/{informe['total']} casos",
                         "explicacion": fallo})
        if not con_ejemplar or _todo_bien(informe):
            break
        mensajes += [{"role": "assistant", "content": respuesta},
                     {"role": "user", "content": _correccion(informe, repetido=codigo == anterior)}]
    return {"codigo": codigo, "informe": informe, "vueltas": len(llamadas), "llamadas": llamadas}


def _todo_bien(informe: dict) -> bool:
    return informe["aprobados"] == informe["total"] and not informe["problemas"]


def _correccion(informe: dict, repetido: bool = False) -> str:
    lineas = [*informe["problemas"], *(c["explicacion"] for c in informe["casos"] if not c["ok"])]
    lineas = list(dict.fromkeys(lineas))[:MAX_LINEAS]  # sin repetidos: a un modelo pequeño lo marea el ruido
    aviso = "\nHas devuelto exactamente el mismo código que antes: tienes que cambiarlo." if repetido else ""
    return ("Ejemplar probó tu código y falla:\n" + "\n".join(f"- {l}" for l in lineas) + aviso +
            "\n\nCorrige la función y responde de nuevo solo con el bloque ```python``` completo.")
