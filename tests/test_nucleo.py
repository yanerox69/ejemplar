import pytest

from ejemplar.aislado import probar, revisar
from ejemplar.ficha import ERROR, FichaInvalida, cargar_banco, ficha_del_banco, leer_ficha
from ejemplar.referencia import SOLUCIONES

IDS = [f["id"] for f in cargar_banco()]


def test_el_banco_tiene_12_fichas_y_112_casos():
    contratos = [ficha_del_banco(i) for i in IDS]
    assert len(contratos) == 12
    assert sum(len(c["casos"]) + len(c["ocultos"]) for c in contratos) == 112
    assert set(SOLUCIONES) == set(IDS)


@pytest.mark.parametrize("id_ficha", IDS)
def test_la_referencia_pasa_todos_los_casos(id_ficha):
    informe = probar(ficha_del_banco(id_ficha), SOLUCIONES[id_ficha], incluir_ocultos=True)
    fallos = [c for c in informe["casos"] if not c["ok"]]
    assert informe["problemas"] == [] and fallos == [], fallos


def test_round_de_python_falla_la_trampa_del_igtf():
    codigo = "def calcular_igtf(monto, moneda):\n    return round(float(monto) * 0.03, 2)\n"
    informe = probar(ficha_del_banco("igtf"), codigo, incluir_ocultos=True)
    assert informe["aprobados"] < informe["total"]


def test_markdown_con_firma_y_contradiccion():
    contrato = leer_ficha(
        "# IVA\nFunción: calcular_iva(monto)\nEl 16 %.\n\n"
        "| monto | iva |\n|---|---|\n| 100 | 16.00 |\n| -1 | error |\n| 100 | 17.00 |\n"
    )
    assert contrato["funcion"] == "calcular_iva" and contrato["parametros"] == ["monto"]
    assert contrato["casos"][1]["salida"] == ERROR
    assert len(contrato["contradicciones"]) == 1


def test_csv_sin_firma_usa_la_cabecera():
    contrato = leer_ficha("a,b,suma\n1,2,3\n", funcion="sumar(a, b)")
    assert contrato["casos"] == [{"entrada": {"a": 1, "b": 2}, "salida": 3}]


def test_ficha_vacia_da_error_claro():
    with pytest.raises(FichaInvalida):
        leer_ficha("   ")


@pytest.mark.parametrize("codigo", [
    "import os\n",
    "x = open('a')\n",
    "x = ().__class__\n",
    "import socket\n",
])
def test_revision_estatica_rechaza_lo_peligroso(codigo):
    assert revisar(codigo)


def test_bucle_infinito_se_corta():
    informe = probar(ficha_del_banco("iva"), "def calcular_iva(monto):\n    while True:\n        pass\n")
    assert informe["aprobados"] == 0 and "tardó" in informe["problemas"][0]
