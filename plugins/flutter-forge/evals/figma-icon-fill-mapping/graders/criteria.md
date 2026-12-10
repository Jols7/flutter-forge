---
type: llm
weight: 2
---

The answer follows forge-figma's icon mapping (`figma-mapping.md` § Icons):
- Glyph, family and FILL are taken from the design context (FILL 0, Rounded), not from the capture or the story; the story's "Rounded" without FILL is noted as a design ↔ story difference where the design wins.
- It maps to `Icons.calendar_today_outlined` (an approximation for Rounded FILL 0) and says that `Icons.calendar_today_rounded` is the **filled** rounded glyph, so the current code is a defect (variant mismatch) owned by `forge-presentation`.
- It does not switch to `Symbols.*` because the package is declared but unused and the profile does not set `design.icons.package: material_symbols`; it may propose that as a decision (exact match with `Symbols.calendar_today_rounded`, fill 0).
- It writes (or describes) a row of the `## Icons` table with element, glyph, family, FILL, constant and source, and says the constant must exist in the project's SDK (`check_icons.py`); a missing constant would be a gap `D-n`, not a literal.
