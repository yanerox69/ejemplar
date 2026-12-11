"""Corre dentro del subproceso aislado. Lee {codigo, funcion, parametros, entradas}
por stdin, ejecuta cada caso y escribe los resultados en JSON por stdout."""

import datetime
import decimal
import json
import sys


def a_json(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    if isinstance(v, decimal.Decimal):
        return str(v)
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    if isinstance(v, dict):
        return {str(k): a_json(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [a_json(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted((a_json(x) for x in v), key=repr)
    return repr(v)


def main():
    datos = json.loads(sys.stdin.read())
    espacio = {"__name__": "codigo_del_agente"}
    try:
        exec(compile(datos["codigo"], "codigo.py", "exec"), espacio)
        funcion = espacio[datos["funcion"]]
    except KeyError:
        print(json.dumps({"fatal": f"El código no define la función '{datos['funcion']}'."}))
        return
    except Exception as e:
        print(json.dumps({"fatal": f"{type(e).__name__}: {e}"}))
        return
    resultados = []
    for entrada in datos["entradas"]:
        try:
            valor = funcion(*[entrada[p] for p in datos["parametros"]])
            resultados.append({"lanzo": False, "valor": a_json(valor)})
        except Exception as e:
            resultados.append({"lanzo": True, "excepcion": f"{type(e).__name__}: {e}"})
    print(json.dumps({"resultados": resultados}, ensure_ascii=False))


main()
