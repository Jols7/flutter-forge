# `design.md` template

The file is a **specification**, not a sketch: `forge-presentation` implements from it and does
not look at the design again. `scripts/lint_design.py` checks the structure; the rules for every
measure are in `fidelity.md`. Headings may be written in the project's language; the lint accepts
the Spanish forms (Tokens, Componentes, Pantallas, Medidas, Comportamiento responsivo, Textos, Íconos,
Referencias).

```markdown
# Design — <Feature>
Figma: <file>/<frame> · Read: YYYY-MM-DD · Mode: feature|standalone|delta · Story: yes|no · Calls: variables 1 · metadata 1 · context 2 · screenshots 3

## Tokens
| Figma token | Figma value | Flutter | Status |
|---|---|---|---|
| Schemes/Primary | #ff7e2b | AppColors.primary | ✓ |
| Schemes/Outline Variant | #d7c2b9 | AppColors.outlineVariant | ✓ |
| State Layers/Primary/Opacity-16 | #8d4e2a @16% | — | **gap D-1** |
| Schemes/On Primary | #ffffff | AppColors.white (same value) | **gap D-2** |

Typography: Title/Medium → titleMedium · Body/Small → bodySmall · Headline/Super small (Unbounded 20) → **gap D-3** ·
Family: Montserrat (title/*) not in the theme → **gap D-4**

## Gaps
| Id | Design value | Nearest in project | Visible difference | Decides |
|---|---|---|---|---|
| D-1 | #8d4e2a @16% | `primary` (#ff7e2b) @16% | border tint slightly warmer | team |
| D-4 | Montserrat Medium | DMSans | glyph shapes on titles, values and buttons | team |
| D-5 | icon `edit_square`, FILL 0 | `Icons.edit_square` (filled) | filled instead of outlined | team (`material_symbols_icons`, or accept the filled one) |

## Components
| Figma component | Decision | Widget / path | Notes |
|---|---|---|---|
| Button · Filled | reuse | AppPrimaryButton (`lib/core/widgets/buttons/app_primary_button.dart`) | |
| Amount field | extend | AppAmountField + `currencyGap` (optional) | old callers unchanged |
| Account option | create (feature) | transfers/presentation/widgets/account_option_tile.dart | only in this flow (Figma description) |

Material widgets with their own measures (only the ones that differ):
| Widget | Design | Material default | Decision |
|---|---|---|---|
| ListTile leading | 40×40 avatar | 56 min width, 48 min leading | parameters (`minLeadingWidth`, `contentPadding`) |

## Screens
### New transfer (node 12:345) — layout
Nesting and gaps exactly as in Figma; never flatten a nested column.
```
Scaffold → SingleChildScrollView → Padding(h 16) → Column(gap 16)
  ├─ Column(gap 24)                                  ← the gap of this level is 24, not 16
  │    ├─ CurrencySelector
  │    ├─ Column(gap 8, center): label · AmountField · underline
  │    └─ LevelBar
  ├─ Row(gap 4): Divider · Icon(24) · Divider
  └─ PreviewCard (states below)
Footer: AppPrimaryButton("Transferir")
```

#### Measures
One row per visible element that has a measure the template cannot infer. Sizes say `fixed` or
`flexible`. Color and role are per element (a label and its value can differ). *Spacing* is the gap
between children (not a design gap). *Source*: `Figma` (design context), `metadata` or `capture`
(sampled); tag anything inferred as `[inferido]` or `[inferido: motivo]`. Hex values belong only in
Tokens, Gaps and References, not in this table. One **single number** per cell: when the design gives a
range or an inset (a 12 dp frame around a 4 dp bar, a gap of "0 to 4"), resolve it to the painted value
and tag it `[inferido: motivo]`. *Alignment* uses Flutter's words (`start`, `center`, `end`, `baseline`,
`stretch`, `spaceBetween`), never "bottom". The layout tree's gaps and this table are both normative.
| Element | Size | Padding | Spacing | Radius / border | Alignment | Type role | Color token | Source |
|---|---|---|---|---|---|---|---|---|
| Preview card | flexible (min none) | 16 | 16 | 16 / 1 · primary @16% (D-1) | center | — | surfaceContainerLow | Figma |
| "Ganarías" | flexible | — | — | — | end | bodySmall | onPrimaryContainer | Figma |
| Summary row label | flexible (`Expanded`) | — | 8 between rows | — | start | bodySmall | onSurfaceVariant | Figma |
| Summary row value | flexible (`Flexible`) | — | — | — | end | titleMedium | onSurface | Figma |
| Underline | fixed 1 high · width relative | — | — | — | center | — | primary `[inferido: muestreo]` | capture |

### States
| State | Node | Shows | Shares layout with |
|---|---|---|---|
| amount below minimum | 12:400 | field error text | main |
| preview loading | 12:410 | 3-line skeleton inside the card | main |
| preview error | 12:420 | inline error + "Reintentar" | main |

A state that shares a block with another one (header, chips, progress) does not repeat it: list it in
*Shares layout with*, and its verdict inherits the shared block's defects once. Every state with a node
has its own capture in References (the lint fails otherwise).

## Responsive behavior
One rule per row, no alternatives ("maxLines 1 or wrap" forces the implementer to guess). A fraction
states its reference ("0.75 of the available width", or "of the amount's width").
| Component | Width rule | When space runs out | Source |
|---|---|---|---|
| Summary row | label `Expanded`, value `Flexible` | label wraps; value `FittedBox(scaleDown)` | inferido |
| Preview card | fill; design min 300 ignored (does not fit 320 dp) | grows in height | Figma (auto-layout fill) |
| Underline | fixed 268 in the design | `FractionallySizedBox` of the amount width | inferido |
Devices: phones from 320 dp, tablet, landscape; text scale 1.0 to 2.0 (`fidelity.md` § 4).

## Copy
Every visible text of every state, read from the **text nodes of the design context** (never from the
capture). Dynamic parts are written as placeholders with the ARB name (`{amount}`), not the mock value.
*ARB key* is filled by the blueprint or `forge-l10n` (`—` until then). *Source*: `Figma`, or `HU` with
the story's text in quotes when the story wins (`HU §5 "Transferir"`); then add the row to
Differences design ↔ story. `scripts/check_copy.py` compares this table with the base ARB.
| Node | State | Figma text | ARB key | Source |
|---|---|---|---|---|
| 12:351 | main | Nueva transferencia | newTransferTitle | Figma |
| 12:388 | main | Enviar | transferSubmit | HU §5 "Transferir" |
| 12:421 | preview error | No pudimos calcular la vista previa | transferPreviewError | Figma |
| 12:423 | preview error | Reintentar | commonRetry | Figma |
| 12:362 | main | Ganarías {amount} | transferEarnings | Figma |

## Icons
Every icon of every state. Material Symbols icons are **text nodes** (a font ligature) whose layer is
`icon/<name>`: glyph, family, `FILL`, `wght` and `GRAD` come from the design context
(`font-family`, `fontVariationSettings`), never from the capture or the story. The constant follows
`figma-mapping.md` § Icons and must exist in the project's SDK (`icons.dart`) or package; when it does
not, the row cites a gap `D-n`. `scripts/check_icons.py` compares this table with the code.
| Element | Glyph | Family | FILL | Flutter constant | Source |
|---|---|---|---|---|---|
| Date field | calendar_today | Rounded | 0 | `Icons.calendar_today_outlined` (approximate: Material Icons has no Rounded FILL 0) | Figma (node 12:370, wght 400, GRAD 0) |
| Edit note | edit_square | Rounded | 0 | — (`Icons.edit_square_outlined` does not exist in the SDK) → **gap D-5** | Figma (node 12:372) |
| Preview error | error | Rounded | 1 | `Icons.error` | Figma (node 12:425) |

## References
Column *Capture* is required: one capture per screen and per state with a node (`fidelity.md` § 7),
named `refs/<screen>-<state>.png`. The render of the fidelity phase goes to `refs/impl/` with the same
name.
| Screen / state | Node | Capture |
|---|---|---|
| New transfer · result | 12:345 | `refs/new-transfer-result.png` |
| New transfer · amount below minimum | 12:400 | `refs/new-transfer-amount-below-minimum.png` |
| New transfer · loading | 12:410 | `refs/new-transfer-loading.png` |
| New transfer · preview error | 12:420 | `refs/new-transfer-preview-error.png` |

## Semantics (only when `a11y: on`)
Omit this section when `off`. Labels per icon-only control, reading order, heading nodes, alt text
for meaningful images; rules in `forge-presentation/references/accessibility.md`.
| Component | Label / alt text | Role | Reading order |
|---|---|---|---|

## Assets
Illustrations and images only; icons live in § Icons, never as assets.
| Asset | Source node | Path | Variants |
|---|---|---|---|
| empty_transfers.png | 12:500 | assets/images/empty_transfers.png | 1x/2x/3x |

## Differences design ↔ story
- Button copy "Enviar" in Figma vs "Transferir" in story §5 → followed the story.
(Without a story: write "No story. Behavior marked `[por confirmar]`.")

## Accepted differences and verdict
Filled by the verify step / fidelity phase (`visual-verify.md`). When a `delta.md` exists in the same
folder, it holds the detailed verdict and this section only points to it. One row **per state**:
pass · pass-with-accepted · fail · unverified (with the reason). The run's verdict is the worst state.
| Screen / state | Verdict | Accepted differences (reason) | Defects (owner) |
|---|---|---|---|
| New transfer · result | pass-with-accepted | Montserrat → DMSans (D-4); "Enviar" → "Transferir" (story wins) | — |
| New transfer · loading | fail | — | V-1 (forge-presentation) |

Defects (layers 1–3 of `visual-verify.md`):
| # | State | Element | Design | Code (`file:line`) | Type | Weight | Evidence | Owner |
|---|---|---|---|---|---|---|---|---|
| V-1 | loading | skeleton line 2 | fills the card | `preview_skeleton.dart:31` `width: 280` | layout | high | visual | forge-presentation |

Layers run: static ✓ · visual 4/4 states · responsive 4 states × 9 · `check_copy` 0 · `check_icons` 0.
```
