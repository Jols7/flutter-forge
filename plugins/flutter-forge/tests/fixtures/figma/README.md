# forge-figma script fixtures

Used by `tests/test_figma_scripts.py`. Neutral demo domain (`transfers`).

- `copy/`: a `design.md` with a Copy table, a gen-l10n project (`l10n.yaml`, `lib/l10n/app_es.arb`) and a
  page that shows ARB keys. Seeded defects: a text missing from the ARB, a text that differs, a key that is
  not in the ARB, and a key the code shows that the table does not list.
- `icons/`: a `design.md` with an Icons table, a widget that uses `Icons.*`, and `sdk/icons.dart`, a
  trimmed stand-in for the SDK's `packages/flutter/lib/src/material/icons.dart` (same declaration format).
