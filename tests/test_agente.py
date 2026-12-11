from ejemplar import agente, medir
from ejemplar.ficha import ficha_del_banco, publico
from tests.referencia import SOLUCIONES

MALO = "def calcular_igtf(monto, moneda):\n    return round(float(monto) * 0.03, 2)\n"


class ModeloFalso:
    """Responde por turnos y guarda lo que recibe."""

    def __init__(self, *respuestas):
        self.respuestas, self.recibido = list(respuestas), []

    def __call__(self, mensajes):
        self.recibido.append(mensajes)
        return f"Aquí va:\n```python\n{self.respuestas.pop(0)}```\nListo."


def test_extrae_el_bloque_de_codigo():
    assert agente.extraer_codigo("hola\n```python\nx = 1\n```") == "x = 1\n"
    assert agente.extraer_codigo("x = 2") == "x = 2\n"


def test_con_ejemplar_corrige_en_la_segunda_vuelta():
    falso = ModeloFalso(MALO, SOLUCIONES["igtf"])
    r = agente.construir(publico(ficha_del_banco("igtf")), falso)
    assert r["vueltas"] == 2 and r["informe"]["aprobados"] == r["informe"]["total"]
    correccion = falso.recibido[1][-1]["content"]
    # solo casos visibles: el 16.5 de la trampa es oculto y no puede aparecer
    assert "Ejemplar probó tu código" in correccion and '"VES"' in correccion and "16.5" not in correccion


def test_el_modelo_solo_tiene_una_vuelta_con_el_mismo_enunciado():
    solo, con = ModeloFalso(MALO), ModeloFalso(SOLUCIONES["igtf"])
    contrato = publico(ficha_del_banco("igtf"))
    assert agente.construir(contrato, solo, con_ejemplar=False)["vueltas"] == 1
    agente.construir(contrato, con)
    assert solo.recibido[0] == con.recibido[0]  # comparación justa: mismo primer mensaje


def test_el_enunciado_no_filtra_casos_ocultos():
    texto = agente.enunciado(publico(ficha_del_banco("igtf")))
    assert '"16.5"' not in texto and "lanza un error" not in texto.split("Ejemplos")[0]


def test_medir_puntua_con_ocultos():
    contrato = ficha_del_banco("igtf")
    fila = medir.medir_ficha(contrato, ModeloFalso(MALO, MALO, SOLUCIONES["igtf"]))
    assert not fila["solo_modelo"]["resuelta"] and fila["solo_modelo"]["total"] == 9
    assert fila["con_ejemplar"]["resuelta"] and fila["con_ejemplar"]["vueltas"] == 2


def test_un_error_del_modelo_no_rompe_la_medicion():
    def roto(_):
        raise RuntimeError("sin cuota")

    fila = medir.medir_ficha(ficha_del_banco("iva"), roto)
    assert "sin cuota" in fila["con_ejemplar"]["error"]
