"""Soluciones de referencia de las 12 fichas del banco: deben pasar los 112 casos.

Cada solución es texto, porque se prueba igual que el código de un agente:
pasa por la revisión estática y se ejecuta en el entorno aislado.
"""

SOLUCIONES = {
    "iva": '''
from decimal import Decimal, ROUND_HALF_UP


def calcular_iva(monto):
    m = Decimal(monto)
    if m < 0:
        raise ValueError("El monto no puede ser negativo.")
    return str((m * Decimal("0.16")).quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
    "igtf": '''
from decimal import Decimal, ROUND_HALF_UP


def calcular_igtf(monto, moneda):
    m = Decimal(monto)
    if m < 0:
        raise ValueError("El monto no puede ser negativo.")
    tasa = Decimal("0") if moneda.strip().upper() == "VES" else Decimal("0.03")
    return str((m * tasa).quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
    "islr": '''
from decimal import Decimal, ROUND_HALF_UP

TRAMOS = [(1000, "0.06", 0), (1500, "0.09", 30), (2000, "0.12", 75), (2500, "0.16", 155),
          (3000, "0.20", 255), (4000, "0.24", 375), (6000, "0.29", 575), (None, "0.34", 875)]


def calcular_islr(ingreso_ut):
    i = Decimal(ingreso_ut)
    if i < 0:
        raise ValueError("El ingreso no puede ser negativo.")
    for limite, tasa, sustraendo in TRAMOS:
        if limite is None or i <= limite:
            return str((i * Decimal(tasa) - sustraendo).quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
    "imc": '''
from decimal import Decimal, ROUND_HALF_UP


def clasificar_imc(peso_kg, estatura_m):
    p, e = Decimal(peso_kg), Decimal(estatura_m)
    if p <= 0 or e <= 0:
        raise ValueError("Peso y estatura deben ser mayores que cero.")
    imc = p / (e * e)
    if imc < Decimal("18.5"):
        categoria = "bajo peso"
    elif imc < 25:
        categoria = "normal"
    elif imc < 30:
        categoria = "sobrepeso"
    else:
        categoria = "obesidad"
    return {"imc": str(imc.quantize(Decimal("0.1"), ROUND_HALF_UP)), "categoria": categoria}
''',
    "cedula": '''
import re

PATRON = re.compile(r"([VvEe])[- ]?(\\d{1,3}(?:\\.\\d{3})+|\\d{6,8})")


def normalizar_cedula(texto):
    m = PATRON.fullmatch(texto.strip())
    digitos = m.group(2).replace(".", "") if m else ""
    if not 6 <= len(digitos) <= 8:
        raise ValueError(f"Cédula no válida: {texto!r}")
    return f"{m.group(1).upper()}-{digitos}"
''',
    "dias_habiles": '''
from datetime import date, timedelta


def dias_habiles(desde, hasta):
    d, h = date.fromisoformat(desde), date.fromisoformat(hasta)
    if h < d:
        raise ValueError("'hasta' es anterior a 'desde'.")
    return sum((d + timedelta(n)).weekday() < 5 for n in range((h - d).days + 1))
''',
    "conversion": '''
from decimal import Decimal, ROUND_HALF_UP


def usd_a_bs(monto_usd, tasa):
    m, t = Decimal(monto_usd), Decimal(tasa)
    if t <= 0 or m < 0:
        raise ValueError("La tasa debe ser mayor que 0 y el monto no negativo.")
    return str((m * t).quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
    "notas": '''
from decimal import Decimal, ROUND_HALF_UP


def nota_final(notas):
    valores = [Decimal(n) for n in notas]
    if not valores or any(v < 0 or v > 20 for v in valores):
        raise ValueError("Hace falta al menos una nota y todas entre 0 y 20.")
    nota = int((sum(valores) / len(valores)).quantize(Decimal("1"), ROUND_HALF_UP))
    return {"nota": nota, "estado": "aprobado" if nota >= 10 else "reprobado"}
''',
    "descuento": '''
from decimal import Decimal, ROUND_HALF_UP


def total_con_descuento(cantidad, precio):
    c, p = int(cantidad), Decimal(precio)
    if c < 1 or p < 0:
        raise ValueError("Cantidad mínima 1 y precio no negativo.")
    descuento = Decimal("0.10") if c >= 50 else Decimal("0.05") if c >= 10 else Decimal("0")
    return str((c * p * (1 - descuento)).quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
    "telefono": '''
import re


def normalizar_telefono(texto):
    limpio = re.sub(r"[\\s\\-.()]", "", texto)
    if limpio.startswith("+"):
        if not limpio.startswith("+58"):
            raise ValueError("Solo se aceptan números de Venezuela (+58).")
        limpio = limpio[1:]
    if not limpio.isdigit():
        raise ValueError(f"Teléfono no válido: {texto!r}")
    if len(limpio) == 12 and limpio.startswith("58"):
        limpio = limpio[2:]
    elif len(limpio) == 11 and limpio.startswith("0"):
        limpio = limpio[1:]
    if len(limpio) != 10 or limpio[0] not in "42":
        raise ValueError(f"Teléfono no válido: {texto!r}")
    return "+58" + limpio
''',
    "edad": '''
from datetime import date


def edad(nacimiento, fecha):
    n, f = date.fromisoformat(nacimiento), date.fromisoformat(fecha)
    if f < n:
        raise ValueError("La fecha es anterior al nacimiento.")
    return f.year - n.year - ((f.month, f.day) < (n.month, n.day))
''',
    "horas_extra": '''
from decimal import Decimal, ROUND_HALF_UP


def pago_semanal(horas, tarifa):
    h, t = Decimal(horas), Decimal(tarifa)
    if h < 0 or t < 0:
        raise ValueError("Horas y tarifa no pueden ser negativas.")
    total = min(h, 40) * t + max(h - 40, 0) * t * Decimal("1.5")
    return str(total.quantize(Decimal("0.01"), ROUND_HALF_UP))
''',
}
