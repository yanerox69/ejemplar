from datetime import datetime, timezone

from ejemplar.aislado import probar
from ejemplar.certificado import emitir_certificado, huella
from ejemplar.explicar import explicar_fallos
from ejemplar.ficha import ficha_del_banco, leer_ficha
from ejemplar.huecos import buscar_huecos
from ejemplar.referencia import SOLUCIONES

CON_ROUND = "def calcular_igtf(monto, moneda):\n    return round(float(monto) * 0.03, 2)\n"


def _tipos(contrato):
    return {h["tipo"] for h in buscar_huecos(contrato)}


def test_huecos_pide_limites_de_tramo_del_texto():
    huecos = buscar_huecos(ficha_del_banco("descuento"))
    limites = {h["entrada"]["cantidad"] for h in huecos if h["tipo"] == "limite"}
    assert limites == {9, 49}  # enteros como en los ejemplos; 10 y 50 ya son visibles; 1 se descarta


def test_huecos_no_confunde_porcentajes_con_limites():
    huecos = buscar_huecos(ficha_del_banco("iva"))
    assert not any(h["tipo"] == "limite" and h["entrada"]["monto"] == "16" for h in huecos)


def test_huecos_de_texto_fechas_y_listas():
    assert {"vacio", "espacios"} <= _tipos(ficha_del_banco("cedula"))
    assert "bisiesto" in _tipos(ficha_del_banco("edad"))
    assert "vacio" in _tipos(ficha_del_banco("notas"))


def test_huecos_pregunta_redondeo_y_error_si_la_ficha_no_lo_dice():
    contrato = leer_ficha("| monto | iva |\n|---|---|\n| 100 | 16.00 |\n", funcion="iva(monto)")
    assert {"redondeo", "error", "cero", "negativo"} <= _tipos(contrato)


def test_explica_el_redondeo_bancario():
    informe = explicar_fallos(probar(ficha_del_banco("igtf"), CON_ROUND, incluir_ocultos=True), CON_ROUND)
    textos = " ".join(c["explicacion"] for c in informe["casos"] if not c["ok"])
    assert "ROUND_HALF_UP" in textos and "Falta validar" in textos
    assert informe["resumen"]


def test_explica_cuando_todo_pasa():
    informe = explicar_fallos(probar(ficha_del_banco("iva"), SOLUCIONES["iva"]))
    assert all(c["explicacion"] is None for c in informe["casos"])
    assert informe["resumen"] == ["Los 4 casos pasan."]


def test_certificado_cumple_con_huellas_y_firma():
    contrato = ficha_del_banco("iva")
    informe = probar(contrato, SOLUCIONES["iva"])
    cert = emitir_certificado(contrato, SOLUCIONES["iva"], informe,
                              respuestas=[{"pregunta": "¿Negativos?", "respuesta": "Error."}],
                              ahora=datetime(2026, 12, 11, tzinfo=timezone.utc))
    assert cert["aprobado"] and cert["huellas"]["codigo"] == huella(SOLUCIONES["iva"])
    assert "CUMPLE: 4 de 4" in cert["markdown"] and "Revisado y aprobado por" in cert["html"]
    assert "¿Negativos?" in cert["html"] and "2026-12-11" in cert["markdown"]


def test_certificado_no_cumple_y_escapa_html():
    contrato = ficha_del_banco("igtf")
    codigo = CON_ROUND + "# <script>alert(1)</script>\n"
    cert = emitir_certificado(contrato, codigo, probar(contrato, codigo, incluir_ocultos=True))
    assert not cert["aprobado"] and "NO CUMPLE" in cert["html"]
    assert "<script>" not in cert["html"]


def test_la_huella_del_contrato_no_incluye_los_ocultos():
    contrato = ficha_del_banco("iva")
    sin_ocultos = {**contrato, "ocultos": []}
    a = emitir_certificado(contrato, "x", {"casos": [], "aprobados": 0, "total": 0, "problemas": []})
    b = emitir_certificado(sin_ocultos, "x", {"casos": [], "aprobados": 0, "total": 0, "problemas": []})
    assert a["huellas"]["contrato"] == b["huellas"]["contrato"]
