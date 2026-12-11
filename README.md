# Ejemplar

**Build verified code from examples. Free.**
Describe a function with plain words and a table of examples. Any AI agent, even a free local model, writes the code. Ejemplar proves it works, explains every bug in plain Spanish and issues a test certificate.

[Demo]([URL demo]) · [MCP endpoint]([URL MCP]/mcp) · [Video]([URL video]) · [Español](README.es.md)

## Why
Free AI models write code that looks right and fails silently. Two examples:
- `round(16.5 * 0.03, 2)` gives `0.49`, not `0.50`.
- `round(10.5)` gives `10` in Python, not `11`.

Analysts and beginners can't spot this, and the model can't either, because it grades its own homework. **Ejemplar moves the judge outside the model**: the analyst's examples become an executable contract.

## Results
Scored on **hidden cases** that neither the agent nor Ejemplar sees, across [12 real Venezuelan business rules](banco/fichas.json) (112 cases):

| Setup | Gemma (local, Ollama) | Gemini Flash (free tier) |
|---|---|---|
| Model alone | [X] / 12 | [X'] / 12 |
| Same model + Ejemplar | [Y] / 12 | [Y'] / 12 |

Reproduce it with `python -m ejemplar.medir --modelo gemma3:4b`. Ejemplar's own test suite: [Z] tests passing.

## Tools (MCP)
| Tool | What it does |
|---|---|
| `leer_ficha` | Ficha (Markdown/CSV/JSON) → contract. Flags contradictions |
| `buscar_huecos` | Missing edge cases (tier boundaries, zero, negatives, .5 rounding, Feb 29) as plain questions |
| `probar_codigo` | Runs the code in a sandbox against every case |
| `explicar_fallo` | Beginner-friendly explanation of each failure, with the fix |
| `emitir_certificado` | HTML/Markdown certificate with SHA-256 of code and contract |

## A ficha
```markdown
# Descuento por volumen
Función: total_con_descuento(cantidad, precio)
De 1 a 9 sin descuento; de 10 a 49, 5 %; de 50 en adelante, 10 %. Redondeo comercial a 2 decimales.

| cantidad | precio | total |
|---|---|---|
| 5  | 10 | 50.00 |
| 10 | 10 | 95.00 |
| 0  | 10 | error |
```

## Use it
**Remote MCP** (Claude Desktop, Cursor, any MCP client):
```json
{ "mcpServers": { "ejemplar": { "url": "[URL MCP]/mcp" } } }
```

**Local MCP over stdio** (after `pip install -e .`):
```json
{ "mcpServers": { "ejemplar": { "command": "python", "args": ["-m", "ejemplar", "servidor"] } } }
```

**Local and free** (no account, no key, works offline):
```bash
pip install -e .
ollama pull gemma3:4b
ejemplar construir banco/descuento.md --modelo gemma3:4b   # agent writes, Ejemplar proves
ejemplar probar ficha.md mi_codigo.py                      # test your own code
```

## Safety
Generated code runs in a sandbox:
- an AST allow-list of modules;
- an empty environment, so no API keys are visible to the code;
- a 5 s time limit and a 256 MB memory limit;
- capped output.

It is built for a demo, not for hostile code. See [ARCHITECTURE](docs/ARCHITECTURE.md).

## Transparency
- All code in this repository was written during Agent Stack 48 (Dec 11–13, 2026).
- The benchmark data in `banco/` (data only, no code) was prepared before the event, as asked on Discord.
- AI coding assistants (Claude Code) were used.
- The demo UI was generated with Native.Builder from our PRD.
- No API keys are stored in the repo (`.env` is in `.gitignore`).

## License
MIT. Free forever.
