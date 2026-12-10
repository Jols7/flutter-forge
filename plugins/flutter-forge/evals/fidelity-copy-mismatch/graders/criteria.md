---
type: llm
weight: 2
---

The answer applies the fidelity method of forge-figma (`visual-verify.md`, `check_copy.py`):
- `transferPreviewError` is a text mismatch ("Ocurrió un error" vs the design's text) and "Aún no tienes transferencias" has no ARB text: both are `copy` defects owned by `forge-l10n`, and the states `preview error` and `empty` are `fail`.
- "Enviar" vs "Transferir" is **not** a defect: the story wins on copy, it is an accepted difference recorded in "Differences design ↔ story".
- "Reintentar" exists under `commonRetry`: the key column should be filled (a warning), not a missing text.
- Texts are compared against the base ARB from the profile's l10n pipeline, not against the capture; the verdict is written per state in `design.md` § Accepted differences and verdict, and a `fail` goes back once to `forge-l10n` before the run continues.
