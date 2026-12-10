---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Estoy pasando a `design.md` la pantalla "nueva transferencia" de Figma. No cambies archivos.

Lo que devolvió el MCP de Figma para el campo de fecha:
- `get_metadata`: un nodo de **texto** cuya capa se llama `icon/calendar_today` (12:370).
- `get_design_context`: `font-family: 'Material_Symbols_Rounded:Regular'`, `fontVariationSettings: "FILL" 0, "GRAD" 0`, tamaño 24.

La historia de usuario dice "íconos Material Symbols Rounded". En la captura el ícono se ve delgado.
El `pubspec.yaml` declara `material_symbols_icons`, pero ningún archivo de `lib/` usa `Symbols.`; el perfil
no tiene `design.icons`. El código actual usa `Icons.calendar_today_rounded`.

¿Qué constante de Flutter va, cómo queda la fila en `design.md` y qué pasa con el código actual?

Usa flutter-forge (forge-figma).
