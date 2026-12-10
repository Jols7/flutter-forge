"""Tests for forge-figma's scripts (theme_tokens.py, lint_design.py, check_copy.py, check_icons.py) and
forge-audit's check_responsive.py.
Run: python3 -m unittest discover -s plugins/flutter-forge/tests -v"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "forge-figma", "scripts")


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tokens_mod = load("theme_tokens")
lint_mod = load("lint_design")
copy_mod = load("check_copy")
icons_mod = load("check_icons")
FIXTURES = os.path.join(HERE, "fixtures", "figma")
AUDIT_SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "forge-audit", "scripts")
_spec = importlib.util.spec_from_file_location("check_responsive", os.path.join(AUDIT_SCRIPTS, "check_responsive.py"))
resp_mod = importlib.util.module_from_spec(_spec)
import sys as _sys
_sys.path.insert(0, AUDIT_SCRIPTS)
_spec.loader.exec_module(resp_mod)


def write(root: str, rel: str, text: str) -> str:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


APP_COLORS = """
import 'package:flutter/painting.dart';
class AppColors {
  static const white = Color(0xFFFFFFFF);
  static Color get primary => ThemeManager.colors.primary;
  static Color get onSurface => ThemeManager.colors.onSurface;
  static Color get outlineVariant => ThemeManager.colors.outlineVariant;
}
"""
BRAND_COLORS = """
class BrandColors extends ColorsTheme {
  @override
  Color get primary => const Color(0xFFFF7E2B); // Schemes/Primary
  @override
  Color get onSurface => const Color(0xFF221A15);
  @override
  Color get outlineVariant => const Color(0xFFD7C2B9);
}
"""


class ThemeTokensTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(self.root, "lib/core/app_colors.dart", APP_COLORS)
        write(self.root, "lib/theme/brand_colors.dart", BRAND_COLORS)
        write(self.root, "pubspec.yaml", "flutter:\n  fonts:\n    - family: DMSans\n      fonts:\n        - asset: a.ttf\n")
        files = tokens_mod.dart_files(self.root)
        literals, delegates = tokens_mod.scan(files)
        self.tokens = tokens_mod.accessor_tokens("AppColors", literals, delegates)

    def tearDown(self):
        self.tmp.cleanup()

    def match(self, figma: str, value: str) -> dict:
        return tokens_mod.match(figma, tokens_mod.parse_hex(value), self.tokens, "AppColors")

    def test_literal_and_delegated_members_resolve_to_values(self):
        self.assertEqual(self.tokens["white"]["values"], ["FFFFFF"])
        self.assertEqual(self.tokens["primary"]["values"], ["FF7E2B"])

    def test_exact_by_name_and_value(self):
        result = self.match("Schemes/Primary", "#ff7e2b")
        self.assertEqual((result["status"], result["accessor"]), ("exact", "AppColors.primary"))

    def test_same_name_different_value_is_never_silent(self):
        result = self.match("Schemes/Primary", "#2e6b5e")
        self.assertEqual(result["status"], "value-differs")
        self.assertEqual(result["project_values"], ["#FF7E2B"])

    def test_overlay_with_a_base_nobody_has_is_reported(self):
        result = self.match("State Layers/Primary/Opacity-16", "#8d4e2a29")
        self.assertEqual(result["status"], "overlay")
        self.assertEqual(result["candidates"], [])
        self.assertIn("no accessor has base #8D4E2A", result["note"])

    def test_overlay_with_a_known_base_lists_candidates(self):
        result = self.match("State Layers/Primary/Opacity-16", "#ff7e2b29")
        self.assertEqual(result["candidates"], ["AppColors.primary"])

    def test_value_only_match_is_flagged_and_a_gap_is_a_gap(self):
        self.assertEqual(self.match("Schemes/On Primary", "#ffffff")["status"], "by-value")
        self.assertEqual(self.match("Schemes/Nope", "#123456")["status"], "gap")

    def test_camel_case_and_hex_parsing(self):
        self.assertEqual(tokens_mod.camel("Schemes/On Surface Variant"), "onSurfaceVariant")
        self.assertEqual(tokens_mod.parse_hex("#8d4e2a29"), ("8D4E2A", 0.16))
        self.assertIsNone(tokens_mod.parse_hex("not-a-color"))

    def test_fonts_are_read_from_pubspec(self):
        self.assertEqual(tokens_mod.fonts(self.root), ["DMSans"])

    def test_font_names_compare_without_spaces_or_case(self):
        self.assertEqual(tokens_mod.norm_font("DM Sans"), tokens_mod.norm_font("DMSans"))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            tokens_mod.main(["--root", self.root, "--accessor", "AppColors", "--font", "DM Sans", "--font", "Montserrat"])
        self.assertIn("font-missing Montserrat", out.getvalue())
        self.assertNotIn("font-missing DM Sans", out.getvalue())

    def test_dynamic_scheme_has_no_static_values(self):
        write(self.root, ".flutter-forge/profile.yaml", "design:\n  colors: Theme.of(context).colorScheme\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(tokens_mod.main(["--root", self.root, "--match", "Schemes/Primary=#2e6b5e"]), 0)
        self.assertIn("dynamic", out.getvalue())
        self.assertFalse(tokens_mod.IDENT.match(tokens_mod.profile_colors(self.root)))


GOOD_DESIGN = """# Design — Transfer
Figma: file/frame · Read: 2026-11-19 · Mode: feature

## Tokens
| Figma token | Figma value | Flutter | Status |
|---|---|---|---|
| Schemes/Primary | #ff7e2b | AppColors.primary | ✓ |
| State Layers/Primary/Opacity-16 | #8d4e2a @16% | — | **gap D-1** |

## Gaps
| Id | Design value | Nearest | Difference | Decides |
|---|---|---|---|---|
| D-1 | #8d4e2a @16% | primary @16% | warmer tint | team |

## Components
| Figma component | Decision | Widget / path | Notes |
|---|---|---|---|
| Button | reuse | PrimaryButton (`lib/widgets/primary_button.dart`) | |
| Card | create (feature) | features/x/card.dart | |

## Screens
### Transfer (node 12:345) — layout
Column(gap 16)

#### Measures
| Element | Size | Padding | Gap | Radius / border | Alignment | Type role | Color token |
|---|---|---|---|---|---|---|---|
| Card | flexible | 16 | 16 | 16 / 1 | center | — | surfaceContainerLow |

### States
| State | Node | Shows |
|---|---|---|
| loading | 12:410 | skeleton |
| error | 12:420 | inline error |

## Responsive behavior
| Component | Width rule | When space runs out | Source |
|---|---|---|---|
| Card | fill | grows in height | Figma |

## References
| Screen / state | Node | Capture |
|---|---|---|
| Transfer | 12:345 | `refs/transfer.png` |
| Transfer · loading | 12:410 | `refs/transfer-loading.png` |
| Transfer · error | 12:420 | `refs/transfer-error.png` |
"""


class LintDesignTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(self.root, "lib/widgets/primary_button.dart", "class PrimaryButton {}")
        for name in ("transfer", "transfer-loading", "transfer-error"):
            write(self.root, "out/refs/%s.png" % name, "png")

    def tearDown(self):
        self.tmp.cleanup()

    def lint(self, text: str) -> dict:
        path = write(self.root, "out/design.md", text)
        return lint_mod.lint(path, self.root, None)

    def rules(self, report: dict, severity: str = "error") -> set:
        return {f["rule"] for f in report["findings"] if f["severity"] == severity}

    def test_complete_design_has_no_errors_and_counts_its_parts(self):
        report = self.lint(GOOD_DESIGN)
        self.assertEqual(self.rules(report), set())
        self.assertEqual(report["summary"]["gaps"], 1)
        self.assertEqual((report["summary"]["reuse"], report["summary"]["create"]), (1, 1))
        self.assertEqual(report["summary"]["captures"], 3)

    def test_missing_measures_and_responsive_sections_are_errors(self):
        text = GOOD_DESIGN.replace("#### Measures", "#### Notes").replace("## Responsive behavior", "## Other")
        self.assertIn("missing-section", self.rules(self.lint(text)))

    def test_gap_cited_without_a_row_and_duplicate_rows(self):
        self.assertIn("gap-undefined", self.rules(self.lint(GOOD_DESIGN.replace("| D-1 | #8d4e2a @16% | primary @16% | warmer tint | team |\n", ""))))
        dup = GOOD_DESIGN.replace("| D-1 | #8d4e2a @16% | primary @16% | warmer tint | team |\n", "| D-1 | a | b | c | team |\n| D-1 | a | b | c | team |\n")
        self.assertIn("gap-duplicate", self.rules(self.lint(dup)))

    def test_invalid_decision_and_missing_reuse_path(self):
        self.assertIn("decision-invalid", self.rules(self.lint(GOOD_DESIGN.replace("| reuse |", "| maybe |"))))
        self.assertIn("path-missing", self.rules(self.lint(GOOD_DESIGN.replace("lib/widgets/primary_button.dart", "lib/widgets/gone.dart"))))

    def test_captures_are_required_and_must_exist(self):
        self.assertIn("ref-missing", self.rules(self.lint(GOOD_DESIGN.replace("refs/transfer.png", "refs/absent.png"))))
        no_images = GOOD_DESIGN
        for name in ("transfer", "transfer-loading", "transfer-error"):
            no_images = no_images.replace("`refs/%s.png`" % name, "TBD")
        self.assertIn("no-captures", self.rules(self.lint(no_images)))

    def test_spanish_headings_are_accepted(self):
        text = (GOOD_DESIGN.replace("## Components", "## Componentes").replace("## Screens", "## Pantallas")
                .replace("## Responsive behavior", "## Comportamiento responsivo").replace("## References", "## Referencias")
                .replace("#### Measures", "#### Medidas"))
        self.assertEqual(self.rules(self.lint(text)), set())

    def test_inferred_tags_with_a_reason_and_cells_are_counted(self):
        text = GOOD_DESIGN + "\nNote [inferido: muestreo] and [inferido] and [por confirmar]\n| a | inferido |\n"
        summary = self.lint(text)["summary"]
        self.assertEqual((summary["inferred"], summary["to_confirm"]), (3, 1))

    def test_every_state_needs_a_capture_matched_by_node_or_name(self):
        no_error = GOOD_DESIGN.replace("| Transfer · error | 12:420 | `refs/transfer-error.png` |\n", "")
        self.assertIn("state-no-capture", self.rules(self.lint(no_error)))
        by_name = no_error.replace("| Transfer · loading | 12:410 |", "| Transfer · loading · error | — |")
        self.assertNotIn("state-no-capture", self.rules(self.lint(by_name)))

    def test_references_need_a_capture_column(self):
        text = GOOD_DESIGN.replace("| Screen / state | Node | Capture |", "| Screen / state | Node | File |")
        self.assertIn("capture-column", self.rules(self.lint(text)))

    def test_icon_in_measures_without_an_icons_section_warns(self):
        text = GOOD_DESIGN.replace("| Card | flexible | 16 |", "| Calendar icon | fixed 24 | — |\n| Card | flexible | 16 |")
        self.assertIn("icons-missing", self.rules(self.lint(text), "warn"))
        with_icons = text + "\n## Icons\n| Element | Glyph | Family | FILL | Flutter constant | Source |\n|---|---|---|---|---|---|\n| Calendar | calendar_today | Rounded | 0 | `Icons.calendar_today_outlined` | Figma |\n"
        self.assertNotIn("icons-missing", self.rules(self.lint(with_icons), "warn"))

    def test_template_example_meets_the_capture_and_icon_rules(self):
        template = os.path.join(os.path.dirname(SCRIPTS), "references", "design-template.md")
        with open(template, encoding="utf-8") as fh:
            body = fh.read().split("```markdown", 1)[1].rsplit("```", 1)[0]
        rules = {f["rule"] for f in self.lint(body)["findings"]}
        self.assertFalse(rules & {"state-no-capture", "capture-column", "icons-missing", "missing-section"}, rules)

    def test_hex_outside_the_token_tables_only_warns(self):
        report = self.lint(GOOD_DESIGN + "\n## Notes\nUse #123456 here.\n")
        self.assertIn("hex-outside-tokens", self.rules(report, "warn"))
        self.assertEqual(self.rules(report), set())


class CheckCopyTest(unittest.TestCase):
    root = os.path.join(FIXTURES, "copy")
    page = "lib/features/transfers/presentation/pages/new_transfer_page.dart"

    def findings(self, design: str = None, arb: dict = None, files=None) -> list:
        with open(os.path.join(self.root, "design.md"), encoding="utf-8") as fh:
            text = design or fh.read()
        arb = arb or copy_mod.load_arb(os.path.join(self.root, "lib", "l10n", "app_es.arb"))
        used = copy_mod.used_keys(self.root, files, arb) if files else None
        return copy_mod.check(text, arb, used)

    def kinds(self, findings: list, severity: str = "finding") -> list:
        return sorted((f["kind"], f.get("node", "")) for f in findings if f["severity"] == severity)

    def test_missing_different_and_unknown_texts_are_findings(self):
        self.assertEqual(self.kinds(self.findings()), [
            ("key-missing", "12:440"), ("text-mismatch", "12:421"),
            ("text-not-in-arb", "12:363"), ("text-not-in-arb", "12:430")])

    def test_placeholders_spacing_and_icu_branches_match(self):
        nodes = {f.get("node") for f in self.findings()}
        self.assertFalse(nodes & {"12:351", "12:362", "12:364"})

    def test_the_story_text_wins_when_the_source_quotes_it(self):
        self.assertNotIn("12:388", {f.get("node") for f in self.findings()})
        arb = dict(copy_mod.load_arb(os.path.join(self.root, "lib", "l10n", "app_es.arb")), transferSubmit="Enviar")
        mismatch = [f for f in self.findings(arb=arb) if f.get("node") == "12:388"]
        self.assertEqual([f["kind"] for f in mismatch], ["text-mismatch"])
        self.assertIn("story", mismatch[0]["message"])

    def test_text_under_another_key_and_keys_the_code_shows_only_warn(self):
        warns = self.kinds(self.findings(files=[self.page]), "warn")
        self.assertEqual(warns, [("key-not-in-table", ""), ("key-unfilled", "12:423")])

    def test_a_design_without_a_copy_table_is_a_finding(self):
        self.assertEqual([f["kind"] for f in self.findings(design="# Design\n\n## Tokens\n")], ["no-copy-table"])

    def test_base_arb_for_gen_l10n_and_intl_utils(self):
        path, origin = copy_mod.find_arb(self.root, None)
        self.assertEqual((os.path.basename(path), origin), ("app_es.arb", "gen-l10n (l10n.yaml)"))
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        write(tmp, "pubspec.yaml", "name: demo\nflutter_intl:\n  enabled: true\n  main_locale: es_MX\n")
        write(tmp, "lib/l10n/intl_es.arb", '{"title": "Hola"}')
        self.assertEqual(copy_mod.find_arb(tmp, None), (os.path.join(tmp, "lib", "l10n", "intl_es.arb"), "intl_utils"))
        write(tmp, ".flutter-forge/profile.yaml", "l10n:\n  pipeline: gen-l10n\n  arb_dir: lib/i18n\n  template_locale: pt\n")
        self.assertEqual(copy_mod.find_arb(tmp, None)[0], os.path.join(tmp, "lib/i18n", "app_pt.arb"))

    def test_cli_follows_the_script_convention(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = copy_mod.main([os.path.join(self.root, "design.md"), "--root", self.root, "--format", "json", "--no-fail"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["arb"], os.path.join("lib", "l10n", "app_es.arb"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(copy_mod.main([os.path.join(self.root, "design.md"), "--root", self.root]), 1)


ICON_ROW = "| Date field | calendar_today | Rounded | 0 | `%s` | Figma |"
ICONS_NAMES = {"calendar_today", "calendar_today_outlined", "calendar_today_rounded", "chevron_right", "edit_square",
               "error", "error_outlined", "error_rounded"}


class CheckIconsTest(unittest.TestCase):
    root = os.path.join(FIXTURES, "icons")
    widget = "lib/features/transfers/presentation/widgets/transfer_form.dart"

    def table(self, *rows: str) -> list:
        return icons_mod.parse_rows("## Icons\n| Element | Glyph | Family | FILL | Flutter constant | Source |\n|---|---|---|---|---|---|\n"
                                    + "\n".join(rows) + "\n")

    def run_check(self, rows: list, code: str, package: str = "material_icons", policy: str = "strict",
                  symbols: set = None, icons: set = ICONS_NAMES) -> list:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        write(tmp, self.widget, code)
        uses = icons_mod.code_usage(tmp, icons_mod.scope_files(tmp, None))
        return [(f["kind"], f["severity"]) for f in icons_mod.check(rows, uses, package, policy, icons, symbols)]

    def test_fixture_with_outlined_for_fill_0_passes(self):
        sdk = icons_mod.declared(os.path.join(self.root, "sdk", "icons.dart"))
        with open(os.path.join(self.root, "design.md"), encoding="utf-8") as fh:
            rows = icons_mod.parse_rows(fh.read())
        uses = icons_mod.code_usage(self.root, icons_mod.scope_files(self.root, None))
        found = icons_mod.check(rows, uses, "material_icons", "strict", sdk, None)
        self.assertEqual([(f["kind"], f["severity"]) for f in found], [("icon-not-in-table", "warn")])
        self.assertNotIn("event_busy", json.dumps(found))  # an icon inside a comment is not code

    def test_rounded_in_code_for_a_fill_0_design_fails(self):
        found = self.run_check(self.table(ICON_ROW % "Icons.calendar_today_outlined"), "x(Icons.calendar_today_rounded);")
        self.assertEqual(found, [("variant-mismatch", "finding")])

    def test_rounded_in_the_table_for_fill_0_breaks_the_rule(self):
        found = self.run_check(self.table(ICON_ROW % "Icons.calendar_today_rounded"), "x(Icons.calendar_today_rounded);")
        self.assertEqual(found, [("mapping-invalid", "finding")])

    def test_a_constant_missing_from_the_sdk_is_a_gap_not_a_literal(self):
        row = "| Edit | edit_square | Rounded | 0 | `Icons.edit_square_outlined` | Figma |"
        self.assertIn(("constant-unknown", "finding"), self.run_check(self.table(row), "x(Icons.edit_square);"))
        gap = "| Edit | edit_square | Rounded | 0 | — → gap D-5 | Figma |"
        self.assertEqual(self.run_check(self.table(gap), "x(Icons.edit_square);"), [])
        self.assertEqual(self.run_check(self.table(gap), "x(Icons.error);"), [("glyph-missing", "finding"), ("icon-not-in-table", "warn")])

    def test_glyph_missing_and_icons_outside_the_table(self):
        found = self.run_check(self.table(ICON_ROW % "Icons.calendar_today_outlined"), "x(Icons.chevron_right);")
        self.assertEqual(found, [("glyph-missing", "finding"), ("icon-not-in-table", "warn")])

    def test_fill_1_rounded_needs_the_family_policy(self):
        row = "| Error | error | Rounded | 1 | `Icons.error_rounded` | Figma |"
        self.assertEqual(self.run_check(self.table(row), "x(Icons.error_rounded);"), [("mapping-invalid", "finding")])
        self.assertEqual(self.run_check(self.table(row), "x(Icons.error_rounded);", policy="family"), [])

    def test_material_symbols_maps_the_family_exactly(self):
        row = "| Date field | calendar_today | Material Symbols Rounded | 0 | `Symbols.calendar_today_rounded` | Figma |"
        symbols = {"calendar_today", "calendar_today_rounded", "calendar_today_sharp"}
        self.assertEqual(self.run_check(self.table(row), "x(Symbols.calendar_today_rounded);", "material_symbols", symbols=symbols), [])
        self.assertEqual(self.run_check(self.table(row), "x(Icons.calendar_today_outlined);", "material_symbols", symbols=symbols),
                         [("variant-mismatch", "finding")])

    def test_without_the_sdk_constants_are_unverified(self):
        found = self.run_check(self.table(ICON_ROW % "Icons.calendar_today_outlined"), "x(Icons.calendar_today_outlined);", icons=None)
        self.assertEqual(found, [("sdk-unverified", "warn")])

    def test_cli_reads_the_profile_and_follows_the_convention(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        write(tmp, ".flutter-forge/profile.yaml", "design:\n  icons:\n    package: material_symbols\n    fill_policy: family\n")
        write(tmp, self.widget, "x(Icons.calendar_today_outlined);")
        design = write(tmp, "design.md", "## Icons\n| Element | Glyph | Family | FILL | Flutter constant | Source |\n|---|---|---|---|---|---|\n" + ICON_ROW % "Icons.calendar_today_outlined" + "\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = icons_mod.main([design, "--root", tmp, "--icons-dart", os.path.join(self.root, "sdk", "icons.dart"), "--format", "json", "--no-fail"])
        report = json.loads(out.getvalue())
        self.assertEqual((code, report["package"], report["fill_policy"]), (0, "material_symbols", "family"))
        self.assertIn("mapping-invalid", {f["kind"] for f in report["findings"]})


def kinds(source: str, path: str = "lib/features/x/presentation/widgets/w.dart", mode: str = "new") -> list:
    cfg = {"mode": mode, "max_fixed_width": 240}
    return [(f["kind"], f["severity"]) for f in resp_mod.check_text(path, source, cfg)]


class CheckResponsiveTest(unittest.TestCase):
    def test_bare_text_next_to_expanded_is_a_finding(self):
        src = """class W { Widget build(c) => Row(children: [
            Expanded(child: Text(label)),
            Text(value),
        ]); }"""
        self.assertEqual(kinds(src), [("row-text-no-flex", "finding")])

    def test_column_with_text_next_to_expanded_is_a_finding(self):
        src = """Widget b() => Row(children: [Expanded(child: Column(children: [Text(a)])),
            Column(children: [Text(b), Text(c)])]);"""
        self.assertEqual(kinds(src), [("row-text-no-flex", "finding")])

    def test_flexible_or_fittedbox_value_passes(self):
        src = """Widget b() => Row(children: [
            Expanded(child: Text(label)),
            Flexible(child: FittedBox(child: Text(value))),
        ]);"""
        self.assertEqual(kinds(src), [])

    def test_icon_next_to_expanded_text_passes(self):
        self.assertEqual(kinds("Widget b() => Row(children: [Icon(Icons.add), Expanded(child: Text(t))]);"), [])

    def test_two_bare_texts_without_flex_warn_and_legacy_downgrades_the_finding(self):
        self.assertEqual(kinds("Widget b() => Row(children: [Text(a), Text(b)]);"), [("row-texts-no-flex", "warn")])
        legacy = kinds("Widget b() => Row(children: [Expanded(child: Text(a)), Text(b)]);", mode="improve")
        self.assertEqual(legacy, [("row-text-no-flex", "warn")])

    def test_strings_and_comments_do_not_confuse_the_parser(self):
        src = """Widget b() => Row(children: [Expanded(child: Text('a, ) ] [ Text(')), // Text(x)
            Flexible(child: Text("Row(children: [Text(")))]);"""
        self.assertEqual(kinds(src), [])

    def test_fixed_width_and_height_around_text(self):
        self.assertEqual(kinds("Widget b() => Container(width: 268, height: 1, color: c);"), [("fixed-width", "warn")])
        self.assertEqual(kinds("Widget b() => SizedBox(width: 120, child: Text(t));"), [])
        self.assertEqual(kinds("Widget b() => SizedBox(height: 48, child: Center(child: Text(t)));"), [("fixed-height-text", "warn")])
        self.assertEqual(kinds("Widget b() => SizedBox(height: 8);"), [])

    def test_listview_children_map_media_query_and_form(self):
        self.assertEqual(kinds("Widget b() => ListView(children: items.map((i) => Text(i)).toList());"), [("list-not-builder", "warn")])
        self.assertEqual(kinds("final s = MediaQuery.of(context).size;"), [("media-query-of", "warn")])
        form = "Widget b() => Column(children: [TextField()]);"
        self.assertEqual(kinds(form, "lib/features/x/presentation/pages/p_page.dart"), [("form-no-scroll", "warn")])
        scrolled = "Widget b() => SingleChildScrollView(child: Column(children: [TextField()]));"
        self.assertEqual(kinds(scrolled, "lib/features/x/presentation/pages/p_page.dart"), [])


if __name__ == "__main__":
    unittest.main()
