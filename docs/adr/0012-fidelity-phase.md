# ADR 0012 — A mandatory fidelity phase between tests and e2e

- Status: accepted
- Date: 2026-12-09
- Amends: ADR 0009 (how verification runs; the priority order and the tolerance are unchanged)

## Context

ADR 0009 defined how to verify code against the design (static, then visual "by eye", then responsive), but
nothing made it run. `forge-deliver` did only the static pass at the end of the presentation phase, there was
no phase of its own and no verdict was required. A real run closed with `fidelity: null`:

- `forge-figma` captured one of seven states (the rest "pending if a visual verify is asked");
- `forge-e2e` says it does not compare against the design;
- running verify by hand afterwards found four defects the static pass cannot see: two missing texts and one
  different text (copy), fixed widths in a skeleton, and icons with the wrong variant.

The icon defect came from a naming trap. In Figma the icons are text nodes drawn with a font ligature (layer
`icon/<name>`), and the design context gives the family and axes (`'Material_Symbols_Rounded:Regular'`,
`"FILL" 0, "GRAD" 0`). The story said "Material Symbols Rounded" without FILL. In Flutter, `Icons.x_rounded`
is the **filled** glyph with rounded corners, not Symbols Rounded FILL 0; the nearest Material Icon is
`Icons.x_outlined`, and the exact match is `Symbols.x_rounded` (fill 0) from `material_symbols_icons`.

## Decision

- **New phase `fidelity`, number 9**, after `tests` and before `e2e`. New numbering: 9 fidelity, 10 e2e,
  11 review, 12 fix, 13 report.
  - It needs l10n done (the real texts come from the ARB) and the fixtures and mocks of `forge-tests`.
  - It needs no device, so it does not depend on e2e, which can stay `pending-run`.
  - It runs before review so Gate 3 sees corrected code.
  - After fix it is too late to detect: the fix phase only repeats the cheap checks (`check_icons`,
    `check_copy`, static comparison; a render only when layout changed).
- **Mandatory when `design.md` exists.** Without it the run records `skipped: no design`, never silence.
  If `flutter test` cannot run, the verdict is `unverified`, never `pass`.
- **One return, no gate.** A `fail` goes back once to `forge-presentation` (layout, icons) or `forge-l10n`
  (texts), re-runs the tests of the touched files and repeats the phase; a defect that persists is recorded
  with its owner and the run continues. The reviewer reads that verdict and does not recompute it. Interactive
  and unattended runs behave the same. A copy conflict between design and story follows the existing rule:
  the story wins and the difference is recorded.
- **The end of the presentation phase keeps only cheap checks:** analyze, `check_responsive.py`,
  `check_icons.py`.
- **Method (`forge-figma/references/visual-verify.md`), three mandatory layers:**
  1. static: Measures and Tokens against the code, plus a new **Copy** table (texts from the design
     context's text nodes, checked against the base ARB by `check_copy.py`) and a new **Icons** table
     (glyph, family, FILL from the design context, checked by `check_icons.py` against the code and against
     the SDK's `icons.dart`);
  2. visual: a throwaway widget test in `test/_scratch/` renders every state with the project's theme,
     texts and test fixtures at the Figma frame width (`devicePixelRatio` 1), captures it with
     `RepaintBoundary.toImage` inside `runAsync` into `refs/impl/` with the Figma capture's name, and the
     agent compares both images and writes one row per difference (type, weight, evidence, owner);
  3. responsive: 320/390/768 dp × text scale 1.0/1.5/2.0 over **every** state, plus `check_responsive.py`.
- **Fonts in the render:** load every family listed in the test bundle's `FontManifest.json` with
  `FontLoader`. With `uses-material-design: true` the manifest already includes `MaterialIcons` (copied
  from the SDK's `bin/cache/artifacts/material_fonts/`), so no SDK path is hardcoded. Verified on Flutter
  3.38.4: an `Icons.add` renders as a box before loading and as the glyph after.
- **Every state with a node has a Figma capture** (`refs/<screen>-<state>.png`); `lint_design.py` fails
  otherwise.
- **Icon mapping:** FILL 0 → `Icons.<glyph>_outlined`; FILL 1 → `Icons.<glyph>`, or `_rounded` / `_sharp`
  with `design.icons.fill_policy: family`; `Symbols.<glyph>[_rounded|_sharp]` with
  `design.icons.package: material_symbols`. Every constant is checked against the project's SDK; a missing
  one is a gap `D-n`, never a literal. `forge-profile` suggests `material_symbols` only when the package is
  declared **and** used.

## Alternatives discarded

- **Pixel goldens** (`matchesGoldenFile`): the design's font family (for example Montserrat) can differ
  from the theme's (for example DMSans), which is an accepted gap, not a defect; goldens would fail on it
  forever, and they need maintenance on every intended change.
- **Patrol screenshots at e2e checkpoints:** need a device, are slow and fragile, and e2e may be
  `pending-run`; the comparison would then never happen.
- **Automatic pixel diff** against the Figma capture: fonts, mock data and anti-aliasing give false
  positives (already rejected in ADR 0009).
- **Keeping verification inside the presentation phase:** the texts and the fixtures do not exist yet at
  that point, which is how the copy defects slipped through.

## Consequences

- `state.json` / `result.json`: `phases` gains `fidelity`; the optional `design.fidelity` block gains
  `unverified` and `skipped`, `states_compared`, `states_total`, `copy_mismatches`, `icon_mismatches` and
  `reason`. `schema` stays `1`. Orchestrators that hardcode the phase list or count phases must add `fidelity`.
- `forge-metrics` attributes a `forge-figma` call after the build phases to `fidelity` when there is no
  `phase_log`.
- `forge-figma` makes more screenshot calls (one per state) and the run spends one widget-test execution
  per screen. The throwaway test never reaches the diff.
- `forge-tests`' committed responsive matrix still covers the states that change layout; the fidelity phase
  covers every state in its throwaway test.
