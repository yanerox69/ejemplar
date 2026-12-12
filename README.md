# Ejemplar

**Build verified code from examples. Free.**
Describe a function with plain words and a table of examples. Any AI agent, even a free local model, writes the code. Ejemplar proves it works, explains every bug in plain Spanish and issues a test certificate.

[Demo](https://dsivut3ep7opbx673kmozubdu.nativelyai.app) · [MCP endpoint](https://ejemplar.onrender.com/mcp) · [Wellknown](https://wellknown.network/agents/ejemplar) · [Español](README.es.md)

## Why
Free AI models write code that looks right and fails silently. Two examples:
- `round(16.5 * 0.03, 2)` gives `0.49`, not `0.50`.
- `round(10.5)` gives `10` in Python, not `11`.

Analysts and beginners can't spot this, and the model can't either, because it grades its own homework. **Ejemplar moves the judge outside the model**: the analyst's examples become an executable contract.

## Results
Scored on **hidden cases** that neither the agent nor Ejemplar sees, across [12 real Venezuelan business rules](banco/fichas.json) (112 cases):

| Setup | Gemma 3 4B (local, Ollama; 1 run per rule) | Gemini Flash-Lite (free tier; 3 runs per rule) |
|---|---|---|
| Model alone | 1/12 rules · 52/112 cases (46 %) | 35/36 runs · 335/336 cases |
| Same model + Ejemplar | 2/12 rules · 60/112 cases (54 %) | 34/36 runs · 333/336 cases |
| + analyst answers Ejemplar's questions | 2/12 rules · 56/103 cases (54 %) | 34/36 runs · 307/309 cases |

What this means, honestly:
- A small local model gets better with Ejemplar's feedback (46 % → 54 % of hidden cases), but it still fails most rules.
- A strong model already solves this benchmark; there Ejemplar adds no score. Its value is the proof: an independent test run, a plain-Spanish explanation and a certificate for the analyst to sign, instead of "trust the model".
- In the third row the analyst's answers become examples. Hidden cases they already cover are not scored, so the total drops.

Reproduce it with `python -m ejemplar.medir --modelo gemma3` and `python -m ejemplar.medir --modelo gemini-flash-lite-latest --repeticiones 3`. Raw data: [resultados/](resultados/). Ejemplar's own test suite: 51 tests passing.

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
{ "mcpServers": { "ejemplar": { "url": "https://ejemplar.onrender.com/mcp" } } }
```

**Local MCP over stdio** (after `pip install -e .`):
```json
{ "mcpServers": { "ejemplar": { "command": "python", "args": ["-m", "ejemplar", "servidor"] } } }
```

**Local and free** (no account, no key, works offline):
```bash
pip install -e .
ollama pull gemma3:4b
ejemplar construir descuento --modelo gemma3              # agent writes, Ejemplar proves
ejemplar probar ficha.md mi_codigo.py                      # test your own code
```

## Safety
Generated code runs in a sandbox:
- an AST allow-list of modules;
- an empty environment, so no API keys are visible to the code;
- a 5 s time limit, plus a 256 MB memory limit on Linux;
- capped output.

It is built for a demo, not for hostile code. See [ejemplar/aislado.py](ejemplar/aislado.py).

## Transparency
- All code in this repository was written during Agent Stack 48 (Dec 11–13, 2026).
- The benchmark data in `banco/` (data only, no code) was prepared before the event.
- AI coding assistants (Claude Code) were used. The video narration is a synthetic voice (Microsoft Edge TTS); its terminal scene is an animation of the output of a real run, its app scenes are a recording of the published demo app with the waiting time cut, and the robotic hand and the background music come from a clip generated with Gemini.
- The [demo app](https://dsivut3ep7opbx673kmozubdu.nativelyai.app) was built with Native.Builder from our spec. It calls this server's `/api/probar` and runs no AI model. The server also hosts a [plain page](https://ejemplar.onrender.com/) ([source](ejemplar/demo.html)) with the same checks.
- No API keys are stored in the repo (`.env` is in `.gitignore`).

## License
MIT. Free forever.
