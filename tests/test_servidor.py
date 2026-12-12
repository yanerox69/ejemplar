import json

import pytest
from starlette.testclient import TestClient

from ejemplar import servidor
from ejemplar.cli import main
from ejemplar.ficha import FichaInvalida
from ejemplar.referencia import SOLUCIONES

CABECERAS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def cliente():
    # el gestor de sesiones MCP solo arranca una vez por proceso: un cliente para todo el módulo
    with TestClient(servidor.app) as c:
        yield c


def _rpc(cliente, metodo, params=None):
    r = cliente.post("/mcp", headers=CABECERAS,
                     json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def test_salud_banco_y_wellknown(cliente, monkeypatch):
    assert cliente.get("/salud").json()["ok"]
    assert {"id": "iva", "titulo": "IVA del 16 %"} in cliente.get("/api/banco").json()
    assert cliente.get("/.well-known/wellknown-verify.txt").status_code == 404
    monkeypatch.setenv("WELLKNOWN_VERIFY", "wellknown-verify=wk-abc123")
    assert cliente.get("/.well-known/wellknown-verify.txt").text.strip() == "wellknown-verify=wk-abc123"
    monkeypatch.setenv("WELLKNOWN_VERIFY", "wk_live_secreto")  # una clave pegada por error no se publica
    r = cliente.get("/.well-known/wellknown-verify.txt")
    assert r.status_code == 404 and "secreto" not in r.text


def test_mcp_por_http_lista_5_herramientas_y_las_llama(cliente):
    _rpc(cliente, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "prueba", "version": "0"}})
    nombres = {t["name"] for t in _rpc(cliente, "tools/list")["tools"]}
    assert nombres == {"leer_ficha", "buscar_huecos", "probar_codigo", "explicar_fallo", "emitir_certificado"}
    res = _rpc(cliente, "tools/call", {"name": "leer_ficha", "arguments": {"id_banco": "iva"}})
    contrato = json.loads(res["content"][0]["text"])
    assert contrato["funcion"] == "calcular_iva" and "ocultos" not in contrato


def test_ciclo_completo_con_las_herramientas():
    contrato = servidor.leer_ficha(id_banco="igtf")
    assert servidor.buscar_huecos(contrato)
    malo = "def calcular_igtf(monto, moneda):\n    return round(float(monto) * 0.03, 2)\n"
    resultado = servidor.probar_codigo(contrato, malo)
    explicado = servidor.explicar_fallo(resultado, malo)
    assert any(c["explicacion"] for c in explicado["casos"])
    cert = servidor.emitir_certificado(contrato, SOLUCIONES["igtf"], [{"pregunta": "¿VES?", "respuesta": "0"}])
    assert cert["aprobado"] and "¿VES?" in cert["html"]


def test_el_agente_no_puede_colar_casos_ocultos_ni_contratos_rotos():
    contrato = {**servidor.leer_ficha(id_banco="iva"), "ocultos": [{"entrada": {"monto": "1"}, "salida": "x"}]}
    assert servidor.probar_codigo(contrato, SOLUCIONES["iva"])["total"] == 4
    with pytest.raises(FichaInvalida):
        servidor.probar_codigo({"funcion": "x; import os", "parametros": [], "casos": []}, "")
    with pytest.raises(FichaInvalida):
        servidor.probar_codigo(contrato, "x" * (servidor.MAX_TEXTO + 1))


def test_api_demo_compara_y_certifica(cliente, monkeypatch):
    malo = "def calcular_igtf(monto, moneda):\n    return round(float(monto) * 0.03, 2)\n"
    respuestas = [malo, malo, SOLUCIONES["igtf"]]
    monkeypatch.setattr(servidor.agente, "modelo",
                        lambda _: ("falso", lambda m: f"```python\n{respuestas.pop(0)}```"))
    servidor._demos.clear()
    r = cliente.post("/api/demo", json={"id_banco": "igtf"}).json()
    assert r["funcion"] == "calcular_igtf(monto, moneda)" and r["modelo"] == "falso"
    assert not r["solo_modelo"]["ocultos"]["resuelta"] and r["con_ejemplar"]["ocultos"]["resuelta"]
    assert r["con_ejemplar"]["vueltas"] == 2 and "CUMPLE" in r["certificado_html"]


def test_api_demo_valida_y_limita(cliente):
    servidor._demos.clear()
    assert cliente.post("/api/demo", content=b"no json").status_code == 400
    assert cliente.post("/api/demo", json={"ficha": "x" * 3000}).status_code == 400
    for _ in range(servidor.DEMOS_POR_HORA - 2):
        cliente.post("/api/demo", json={"id_banco": "no-existe"})
    assert cliente.post("/api/demo", json={"id_banco": "iva"}).status_code == 429
    assert isinstance(cliente.get("/api/ejemplos").json(), list)


def test_cli_probar_y_huecos(tmp_path, capsys):
    codigo = tmp_path / "iva.py"
    codigo.write_text(SOLUCIONES["iva"], encoding="utf-8")
    cert = tmp_path / "cert.html"
    assert main(["probar", "iva", str(codigo), "--ocultos", "--certificado", str(cert)]) == 0
    assert "Resultado: 10/10" in capsys.readouterr().out and cert.exists()
    ficha = tmp_path / "ficha.md"
    ficha.write_text("Función: doble(x)\n\n| x | y |\n|---|---|\n| 2 | 4 |\n", encoding="utf-8")
    assert main(["huecos", str(ficha)]) == 0
    assert "es 0" in capsys.readouterr().out
    assert main(["probar", "no-existe", str(codigo)]) == 2


GEMMA_VUELTA_1 = ('from decimal import Decimal, ROUND_HALF_UP\n\n\ndef calcular_iva(monto):\n'
                  '    return str((Decimal(monto) * 0.16).quantize(Decimal("0.01"), ROUND_HALF_UP))\n')


def test_pagina_demo_y_api_probar(cliente):
    assert "Ejemplar" in cliente.get("/").text
    solo_ficha = cliente.post("/api/probar", json={"id_banco": "iva"}).json()
    assert solo_ficha["contrato"]["funcion"] == "calcular_iva" and "informe" not in solo_ficha
    assert "ocultos" not in solo_ficha["contrato"]
    r = cliente.post("/api/probar", json={"id_banco": "iva", "codigo": GEMMA_VUELTA_1}).json()
    assert r["informe"]["aprobados"] == 0
    assert "Decimal('0.16')" in r["informe"]["casos"][0]["explicacion"]
    assert "NO CUMPLE" in r["certificado_html"]
    assert cliente.post("/api/probar", json=["no"]).status_code == 400
    assert cliente.post("/api/probar", json={"ficha": "x" * 3000}).status_code == 400


def test_respuesta_del_analista_entra_como_ejemplo(cliente):
    # la app web reenvía el contrato en JSON con la respuesta del analista como un caso más
    contrato = cliente.post("/api/probar", json={"id_banco": "descuento"}).json()["contrato"]
    casos = contrato["casos"] + [{"entrada": {"cantidad": 9, "precio": "10"}, "salida": "90.00"},
                                 {"entrada": {"cantidad": 0, "precio": "10"}, "salida": {"error": True}}]
    r = cliente.post("/api/probar", json={"contrato": {**contrato, "casos": casos},
                                          "codigo": SOLUCIONES["descuento"]}).json()
    assert r["informe"]["aprobados"] == r["informe"]["total"] == 5
    assert cliente.post("/api/probar", json={"contrato": {"funcion": "x y"}}).status_code == 400
    assert cliente.post("/api/probar", json={"contrato": "hola"}).status_code == 400


@pytest.mark.parametrize("origen, vale", [
    ("https://ejemplar.nativelyai.app", True), ("https://preview.abc.native.builder", True),
    ("https://native.builder.malo.com", False), ("https://malonative.builder", False)])
def test_cors_solo_native_builder(cliente, origen, vale):
    r = cliente.get("/api/banco", headers={"Origin": origen})
    assert (r.headers.get("access-control-allow-origin") == origen) is vale
