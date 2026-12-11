# Ejemplar

**Programa con ejemplos, gratis y comprobado.**
Describe una función con texto llano y una tabla de ejemplos. Cualquier agente de IA, incluso un modelo gratuito y local, escribe el código. Ejemplar demuestra que funciona, explica cada fallo en español llano y emite un certificado de prueba.

[Demo]([URL demo]) · [MCP]([URL MCP]/mcp) · [Vídeo]([URL video]) · [English](README.md)

## Por qué
Los modelos de IA gratuitos escriben código que parece correcto y falla en silencio. Dos ejemplos:
- `round(16.5 * 0.03, 2)` da `0.49` y no `0.50`.
- `round(10.5)` da `10` en Python y no `11`.

Ni los analistas ni los principiantes lo notan, y el modelo tampoco, porque se corrige a sí mismo. **Ejemplar saca al árbitro fuera del modelo**: los ejemplos del analista se convierten en un contrato ejecutable.

## Resultados
Puntuados con **casos ocultos** que ni el agente ni Ejemplar ven, sobre [12 reglas de negocio venezolanas reales](banco/fichas.json) (112 casos):

| Configuración | Gemma (local, Ollama) | Gemini Flash (gratis) |
|---|---|---|
| Modelo solo | [X] / 12 | [X'] / 12 |
| Mismo modelo + Ejemplar | [Y] / 12 | [Y'] / 12 |

Para reproducirlo: `python -m ejemplar.medir --modelo gemma3:4b`. Pruebas propias de Ejemplar: [Z] en verde.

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
{ "mcpServers": { "ejemplar": { "url": "[URL MCP]/mcp" } } }
```

**Local y gratis** (sin cuenta, sin clave y sin conexión):
```bash
pip install -e .
ollama pull gemma3:4b
ejemplar construir banco/descuento.md --modelo gemma3:4b   # el agente escribe y Ejemplar lo demuestra
ejemplar probar ficha.md mi_codigo.py                      # prueba tu propio código
```

## Seguridad
El código generado se ejecuta en un entorno aislado:
- lista blanca de módulos, comprobada sobre el AST;
- entorno vacío, así que el código no ve ninguna clave;
- límites de 5 s y 256 MB;
- salida limitada.

Está pensado para una demo, no para código hostil. Ver [ARQUITECTURA](docs/ARQUITECTURA.md).

## Transparencia
- Todo el código se escribió durante Agent Stack 48 (11–13 de diciembre de 2026).
- Los datos del banco en `banco/` (solo datos, sin código) se prepararon antes del evento, como se consultó en Discord.
- Se usaron asistentes de programación con IA (Claude Code).
- La interfaz de la demo la generó Native.Builder a partir de nuestro PRD.
- No hay claves en el repositorio (`.env` está en `.gitignore`).

## Licencia
MIT. Gratis para siempre.
