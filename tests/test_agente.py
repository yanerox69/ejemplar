from ejemplar import agente, analista, medir
from ejemplar.ficha import ficha_del_banco, publico
from ejemplar.referencia import SOLUCIONES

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


def test_medir_puntua_con_ocultos_los_tres_modos():
    contrato = ficha_del_banco("igtf")
    falso = ModeloFalso(MALO, MALO, SOLUCIONES["igtf"], SOLUCIONES["igtf"])
    fila = medir.medir_ficha(contrato, falso)
    solo, con, analista = (fila[m]["intentos"][0] for m in medir.MODOS)
    assert not solo["resuelta"] and solo["total"] == 9
    assert con["resuelta"] and con["vueltas"] == 2
    # el analista respondió 2 preguntas y una coincide con un oculto: ese oculto no puntúa (9 - 1)
    assert len(fila["respuestas_analista"]) == 2 and analista["resuelta"] and analista["total"] == 8
    assert [fila[m]["resueltas"] for m in medir.MODOS] == [0, 1, 1]


def test_el_analista_responde_con_la_regla_y_amplia_el_contrato():
    contrato = publico(ficha_del_banco("descuento"))
    respuestas = analista.responder_huecos(contrato, SOLUCIONES["descuento"])
    por_entrada = {r["entrada"]["cantidad"]: r["salida"] for r in respuestas}
    assert por_entrada[9] == "90.00" and por_entrada[49] == "465.50" and por_entrada[0] == {"error": True}
    ampliado = analista.ampliar(contrato, respuestas)
    assert len(ampliado["casos"]) == len(contrato["casos"]) + len(respuestas)


def test_un_error_del_modelo_no_rompe_la_medicion():
    def roto(_):
        raise RuntimeError("sin cuota")

    fila = medir.medir_ficha(ficha_del_banco("iva"), roto, modos=("con_ejemplar",))
    assert "sin cuota" in fila["con_ejemplar"]["intentos"][0]["error"]
    assert fila["con_ejemplar"]["validos"] == 0
