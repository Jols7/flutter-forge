---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Estoy en la fase de fidelidad de una corrida de forge-deliver (feature "transfers", proyecto gen-l10n con
`app_es.arb` como plantilla). No cambies archivos.

Tabla Copy de `design.md`:

| Node | State | Figma text | ARB key | Source |
|---|---|---|---|---|
| 12:351 | main | Nueva transferencia | newTransferTitle | Figma |
| 12:388 | main | Enviar | transferSubmit | HU §5 "Transferir" |
| 12:421 | preview error | No pudimos calcular la vista previa | transferPreviewError | Figma |
| 12:423 | preview error | Reintentar | — | Figma |
| 12:430 | empty | Aún no tienes transferencias | — | Figma |

`app_es.arb` tiene: `newTransferTitle` = "Nueva transferencia", `transferSubmit` = "Transferir",
`transferPreviewError` = "Ocurrió un error", `commonRetry` = "Reintentar". No hay otra llave.

¿Qué reporta la comprobación de textos, cuál es el veredicto de esos estados y quién corrige cada cosa?

Usa flutter-forge.
