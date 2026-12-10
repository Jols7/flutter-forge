# Visual verify — how code is compared with the design

The method of the verify mode and of `forge-deliver` phase 9 (fidelity). Tolerance and verdict
words live in `fidelity.md` (§ 2 and § 6); this file says **how** to compare. Decisions and
discarded alternatives: ADR 0012.

Three layers, in this order, **all mandatory**. A later layer never replaces an earlier one: the
static layer catches what a render hides (a token with the same color, a role patched with
`copyWith`), and the render catches what reading misses (a missing text, the wrong icon variant, a
skeleton with a fixed width).

| Layer | Runs | Needs | Catches |
|---|---|---|---|
| 1 Static | always | `design.md`, code, ARB | measures, tokens, copy, icon variant |
| 2 Visual | per state | `flutter test`, fixtures/mocks of `forge-tests` | missing or different elements, layout drift |
| 3 Responsive | per state | `flutter test` | overflow and clipping at 320/390/768 dp × text scale |

When `flutter test` cannot run (no SDK, the project does not build), layers 2 and 3 are not run and
the verdict is `unverified`, never `pass`. Layer 1 still runs and its defects still count.

## 1. Static (no run)

1. **Measures.** Walk the Measures table row by row against the code (gap per nesting level, padding,
   radius and border, alignment, type role, color token), as in `modes.md` § Delta mode. End with
   "rows checked N · differences M".
2. **Tokens.** Each Tokens row resolves to the accessor the code uses; a literal or another token is a
   defect.
3. **Copy.** `python3 scripts/check_copy.py <design.md> --root <project> --files <scope…>`: every text of
   the Copy table against the base ARB of the profile (`gen-l10n` or `intl_utils`). Findings are defects
   of type `copy`, owner `forge-l10n` (or `forge-requirements` when the story must say which text is
   right).
4. **Icons.** `python3 scripts/check_icons.py <design.md> --root <project> --files <scope…>`: glyph and
   variant of every row of the Icons table, constants checked against the SDK's `icons.dart` (or the
   `material_symbols_icons` package). Findings are defects of type `icon`, owner `forge-presentation`.
5. `python3 ../forge-audit/scripts/check_responsive.py --root <project> --files <scope…>` for layer 3.

## 2. Visual (render per state, throwaway widget test)

A widget test renders each state with the project's real theme and texts and saves a PNG beside the
Figma capture. No golden is written and nothing stays in the diff.

**Rules**
- **File:** `test/_scratch/fidelity_<screen>_test.dart`. Add `test/_scratch/` to the project's
  `.gitignore` if it is not there. Delete the file at the end of the phase, pass or fail.
- **Size:** width = the width of the Figma frame of that state (from metadata; not the PNG, which carries
  the canvas margin of `fidelity.md` § 7), `devicePixelRatio` 1, height enough for the whole content (the
  frame height, or more for a scrolling page; never cut the content).
- **States:** mount each state with the fixtures and mocks of `forge-tests` (`helpers.md`), through the
  real state manager:
  - loading: the mocked call returns a `Completer` that never completes;
  - error: the repository fails the way its contract says (returns the failure `Result`, or throws when
    the project's repositories throw);
  - empty: the empty fixture; with data: the 200 fixture (the longest one when there are several).
- **Harness:** the project's `pumpApp` (or equivalent) helper, so the theme, locale and localization
  delegates are the real ones. Never a bare `MaterialApp` with the default theme.
- **Capture:** `RepaintBoundary` + `toImage(pixelRatio: 1)` inside `tester.runAsync`. Save to
  `<run or design folder>/refs/impl/<screen>-<state>.png`, **the same file name** as the Figma capture
  in `refs/`.
- **Pump:** `pump()` (one or two frames), not `pumpAndSettle()`: a loading state animates forever.

**Fonts.** `flutter test` paints every glyph with the Ahem test font (solid boxes) until the real fonts
are loaded. Load every family of the app's font manifest before the first pump:
- `FontManifest.json` in the test bundle lists the families of `pubspec.yaml` (`flutter: fonts:`), the
  fonts of packages (`packages/<package>/<family>`, for example `material_symbols_icons`) and, when
  `uses-material-design: true`, `MaterialIcons` (`fonts/MaterialIcons-Regular.otf`, copied by the tool
  from the SDK's `bin/cache/artifacts/material_fonts/`). Read the manifest; never hardcode a family or
  an SDK path.
- Verified on Flutter 3.38.4 with the recipe below (fonts loaded in `setUpAll`): before loading, an
  `Icons.add` renders as a square and a text as boxes; after loading the manifest both render with their
  real glyphs.
- If a family is still missing (no `uses-material-design`, a font loaded at runtime), its texts or icons
  render as boxes. Write that in the verdict: icons are then verified only by `check_icons.py` (layer 1),
  texts only by `check_copy.py`.

```dart
// test/_scratch/fidelity_new_transfer_test.dart: throwaway, deleted at the end of the phase.
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart'; // or the project's mocking package

import '../helpers/pump_app.dart'; // the project's helper: real theme, locale and l10n

const out = '.flutter-forge/runs/new-transfer/refs/impl';

Future<void> loadAppFonts() async {
  final manifest = json.decode(await rootBundle.loadString('FontManifest.json')) as List<dynamic>;
  for (final family in manifest.cast<Map<String, dynamic>>()) {
    final loader = FontLoader(family['family'] as String);
    for (final font in (family['fonts'] as List).cast<Map<String, dynamic>>()) {
      loader.addFont(rootBundle.load(font['asset'] as String));
    }
    await loader.load();
  }
}

Future<void> capture(WidgetTester tester, GlobalKey key, String name) => tester.runAsync(() async {
      final boundary = key.currentContext!.findRenderObject()! as RenderRepaintBoundary;
      final image = await boundary.toImage(pixelRatio: 1);
      final png = await image.toByteData(format: ui.ImageByteFormat.png);
      File('$out/$name.png')
        ..createSync(recursive: true)
        ..writeAsBytesSync(png!.buffer.asUint8List());
    });

void main() {
  setUpAll(() async => loadAppFonts());

  testWidgets('new-transfer · loading', (tester) async {
    tester.view
      ..physicalSize = const Size(390, 1200) // Figma frame width; height fits the content
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final key = GlobalKey();
    when(() => repository.preview(any())).thenAnswer((_) => Completer<Result<Preview>>().future);
    await tester.pumpApp(RepaintBoundary(key: key, child: NewTransferPage(/* real state manager */)));
    await tester.pump();
    await capture(tester, key, 'new-transfer-loading');
  });
  // One testWidgets per state: error, empty, with data.
}
```

Run it with the project's command (`<sdk.flutter_command> test test/_scratch/`), then delete it.

**Compare.** Open both images of each state (`refs/<screen>-<state>.png` and `refs/impl/<screen>-<state>.png`)
and write one row per difference in `design.md` § Accepted differences and verdict:

| # | State | Element | Design | Code (`file:line`) | Type | Weight | Evidence | Owner |
|---|---|---|---|---|---|---|---|---|
| V-1 | loading | skeleton line 2 | fills the card | `widgets/preview_skeleton.dart:31` `width: 280` | layout | high | visual | forge-presentation |
| V-2 | error | retry button | "Reintentar" | missing | copy | high | visual + check_copy | forge-l10n |
| V-3 | result | calendar icon | `calendar_today`, Rounded, FILL 0 | `Icons.calendar_today_rounded` (filled) | icon | high | check_icons | forge-presentation |

- *Type*: `copy`, `icon`, `layout` or `token`. *Weight* and *Evidence* as in `modes.md` § Delta mode.
- *Owner*: `forge-presentation` (layout, icons, tokens), `forge-l10n` (texts), `forge-requirements` (the
  story must say which text is right), `forge-figma` (a measure missing from `design.md`).
- **No pixel comparison.** The font of the design (for example Montserrat) can differ from the theme's
  (for example DMSans): that is a design gap already recorded (`fidelity.md` § 5), an accepted
  difference, never a defect. Compare elements, order, texts, icons, colors and proportions, not pixels.
- A copy difference where the story wins (`modes.md` § With and without a story) is accepted, written
  in "Differences design ↔ story".

## 3. Responsive (every state)

Render **every state** (not only "with data") at 320, 390 and 768 dp wide × text scale 1.0, 1.5 and 2.0
(heights 568, 844 and 1024), in the same throwaway file. Detect overflow with the project's helper
(`pumpAppAt`, `../../forge-tests/references/helpers.md`) and `tester.takeException()`, or by collecting
`FlutterError.onError` during the pump. Assert that the key content is inside the viewport, as in
`../../forge-tests/references/widget-tests.md` § Responsive matrix. Each failing combination is a
`layout` defect for `forge-presentation`. Add the open findings of `check_responsive.py`.

## Verdict

One verdict per state, in `design.md` § Accepted differences and verdict, with the defect table above:

- `pass` / `pass-with-accepted` / `fail` as in `fidelity.md` § 6;
- `unverified`: the state could not be rendered (no SDK, the page does not build in a test, a family
  renders as boxes and the difference depends on it); say why;
- `skipped`: only for the whole run, when there is no `design.md` (`forge-deliver` records it).

The screen's and the run's verdict is the worst of its states: `fail` > `unverified` >
`pass-with-accepted` > `pass`. Count `states_compared` (rendered and compared) and `states_total` (every
row of States plus each screen's main state) for `state.json`.
