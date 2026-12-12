# Ejemplar

**Programa con ejemplos, gratis y comprobado.**
Describe una función con texto llano y una tabla de ejemplos. Cualquier agente de IA, incluso un modelo gratuito y local, escribe el código. Ejemplar demuestra que funciona, explica cada fallo en español llano y emite un certificado de prueba.

[Demo](https://dsivut3ep7opbx673kmozubdu.nativelyai.app) · [MCP](https://ejemplar.onrender.com/mcp) · [Wellknown](https://wellknown.network/agents/ejemplar) · [English](README.md)

## Por qué
Los modelos de IA gratuitos escriben código que parece correcto y falla en silencio. Dos ejemplos:
- `round(16.5 * 0.03, 2)` da `0.49` y no `0.50`.
- `round(10.5)` da `10` en Python y no `11`.

Ni los analistas ni los principiantes lo notan, y el modelo tampoco, porque se corrige a sí mismo. **Ejemplar saca al árbitro fuera del modelo**: los ejemplos del analista se convierten en un contrato ejecutable.

## Resultados
Puntuados con **casos ocultos** que ni el agente ni Ejemplar ven, sobre [12 reglas de negocio venezolanas reales](banco/fichas.json) (112 casos):

| Configuración | Gemma 3 4B (local, Ollama; 1 intento por regla) | Gemini Flash-Lite (gratis; 3 intentos por regla) |
|---|---|---|
| Modelo solo | 1/12 reglas · 52/112 casos (46 %) | 35/36 intentos · 335/336 casos |
| Mismo modelo + Ejemplar | 2/12 reglas · 60/112 casos (54 %) | 34/36 intentos · 333/336 casos |
| + el analista responde las preguntas de Ejemplar | 2/12 reglas · 56/103 casos (54 %) | 34/36 intentos · 307/309 casos |

Qué significa, sin adornos:
- Un modelo local pequeño mejora con las correcciones de Ejemplar (del 46 % al 54 % de los casos ocultos), pero sigue fallando la mayoría de las reglas.
- Un modelo fuerte ya resuelve este banco; ahí Ejemplar no sube la nota. Su valor es la prueba: una ejecución independiente, una explicación en español y un certificado para firmar, en vez de "confía en el modelo".
- En la tercera fila las respuestas del analista pasan a ser ejemplos. Los casos ocultos que ya cubren no se puntúan, por eso baja el total.

Para reproducirlo: `python -m ejemplar.medir --modelo gemma3` y `python -m ejemplar.medir --modelo gemini-flash-lite-latest --repeticiones 3`. Datos: [resultados/](resultados/). Pruebas propias de Ejemplar: 51 en verde.

## Herramientas (MCP)
| Herramienta | Qué hace |
|---|---|
| `leer_ficha` | Ficha (Markdown, CSV o JSON) → contrato. Avisa de contradicciones |
| `buscar_huecos` | Casos límite que faltan (tramos, cero, negativos, redondeo de .5, 29 de febrero), como preguntas en lenguaje llano |
| `probar_codigo` | Ejecuta el código en un entorno aislado contra cada caso |
| `explicar_fallo` | Explica cada fallo para principiantes, con la solución |
| `emitir_certificado` | Certificado HTML o Markdown con la huella SHA-256 del código y del contrato |

## Cómo usarlo
**MCP remoto** (Claude Desktop, Cursor o cualquier cliente MCP):
```json
{ "mcpServers": { "ejemplar": { "url": "https://ejemplar.onrender.com/mcp" } } }
```

**Local y gratis** (sin cuenta, sin clave y sin conexión):
```bash
pip install -e .
ollama pull gemma3:4b
ejemplar construir descuento --modelo gemma3              # el agente escribe y Ejemplar lo demuestra
ejemplar probar ficha.md mi_codigo.py                      # prueba tu propio código
```

## Seguridad
El código generado se ejecuta en un entorno aislado:
- lista blanca de módulos, comprobada sobre el AST;
- entorno vacío, así que el código no ve ninguna clave;
- límite de 5 s y, en Linux, de 256 MB de memoria;
- salida limitada.

Está pensado para una demo, no para código hostil. Ver [ejemplar/aislado.py](ejemplar/aislado.py).

## Transparencia
- Todo el código se escribió durante Agent Stack 48 (11–13 de diciembre de 2026).
- Los datos del banco en `banco/` (solo datos, sin código) se prepararon antes del evento.
- Se usaron asistentes de programación con IA (Claude Code). La voz del vídeo es sintética (Microsoft Edge TTS); la escena de terminal es una animación con la salida de una ejecución real, las de la app son una grabación de la app publicada sin los tiempos de espera, y la mano robótica y la música salen de un clip generado con Gemini.
- La [app de demostración](https://dsivut3ep7opbx673kmozubdu.nativelyai.app) se hizo con Native.Builder a partir de nuestra especificación. Llama a `/api/probar` de este servidor y no ejecuta ningún modelo de IA. El servidor también ofrece una [página sencilla](https://ejemplar.onrender.com/) ([código](ejemplar/demo.html)) con las mismas pruebas.
- No hay claves en el repositorio (`.env` está en `.gitignore`).

## Licencia
MIT. Gratis para siempre.
