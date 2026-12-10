#!/usr/bin/env python3
"""Compare the Icons table of a forge-figma `design.md` with the icons the code uses.

Usage: check_icons.py DESIGN_MD [--root PROJECT] [--files F ...] [--profile PROFILE.yaml]
                      [--package material_icons|material_symbols] [--fill-policy strict|family]
                      [--icons-dart FILE] [--symbols-dart FILE] [--format text|json] [--no-fail]

The Icons table (`references/design-template.md`): `| Element | Glyph | Family | FILL | Flutter constant | Source |`.
The mapping rule is `references/figma-mapping.md` § Icons:
  material_icons    FILL 0 → Icons.<glyph>_outlined · FILL 1 → Icons.<glyph>
                    (fill_policy `family`: FILL 1 also Icons.<glyph>_rounded / _sharp for a Rounded / Sharp design)
  material_symbols  Symbols.<glyph> (Outlined) · Symbols.<glyph>_rounded · Symbols.<glyph>_sharp, by family

  mapping-invalid    the table's constant breaks the rule (e.g. Icons.x_rounded for FILL 0)  [finding]
  constant-unknown   the table's constant does not exist in the SDK's icons.dart / the
                     material_symbols_icons package (a gap D-n, never a literal)       [finding]
  glyph-missing      a glyph of the table is used nowhere in the files in scope         [finding]
  variant-mismatch   the code uses the glyph with another variant than the table's       [finding]
  icon-not-in-table  the code uses an icon whose glyph is not in the table               [warn]
  sdk-unverified     icons.dart (or the package) could not be found: constants unchecked  [warn]
  no-icons-table     design.md has no Icons section with rows                            [finding]

A row whose constant cell cites a gap `D-n` (or holds no constant) is checked only for glyph-missing:
the variant waits for the gap's decision. Constants are resolved through `.dart_tool/package_config.json` (the `flutter` and
`material_symbols_icons` packages), else $FLUTTER_ROOT or the `flutter` on PATH. Package and fill
policy: flags, else `design.icons.*` in the profile, else material_icons / strict.
Scope: --files, else the Dart files under presentation/, pages/, widgets/, screens/ (generated code
skipped). Same output convention as forge-audit's check_responsive.py. Read-only, stdlib only
(Python 3.9+). Exit 1 when a [finding] exists (unless --no-fail); 2 when the design cannot be read.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlparse

ICONS_HEADINGS = ("icons", "íconos", "iconos")
CONSTANT = re.compile(r"\b(Icons|Symbols)\.(\w+)")
DECLARED = re.compile(r"static\s+const\s+IconData\s+(\w+)\s*=")
IN_SCOPE = re.compile(r"/(presentation|pages|widgets|screens)/")
GENERATED = re.compile(r"(\.g|\.freezed|\.gr|\.config|\.mocks)\.dart$|/generated/|/l10n/")
ICONS_SUFFIX = re.compile(r"_(outlined|rounded|sharp)$")
SYMBOLS_SUFFIX = re.compile(r"_(rounded|sharp)$")
FAMILIES = ("outlined", "rounded", "sharp")


def norm_heading(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[`*_]", "", text)).strip().lower()


def section(text: str, names: Tuple[str, ...]) -> Optional[str]:
    parts = re.split(r"^##\s+(?!#)(.+)$", text, flags=re.M)
    for i in range(1, len(parts), 2):
        head = norm_heading(parts[i])
        if any(head == n or head.startswith(n + " ") or head.startswith(n + "(") for n in names):
            return parts[i + 1]
    return None


def table_rows(block: str) -> List[List[str]]:
    rows = []
    for line in block.splitlines():
        s = line.strip()
        if not s.startswith("|") or re.fullmatch(r"\|[\s:|-]+\|?", s):
            continue
        rows.append([c.strip() for c in s.strip("|").split("|")])
    return rows[1:] if rows else rows


def strip(text: str) -> str:
    """Blank comments and string contents, keeping line numbers."""
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"'(?:\\.|[^'\\\n])*'", "''", text)
    return re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)


def split_constant(cls: str, name: str) -> Tuple[str, str]:
    """(glyph, variant). Icons: bare = filled; Symbols: bare = outlined. `_outline` is part of a glyph."""
    rx = ICONS_SUFFIX if cls == "Icons" else SYMBOLS_SUFFIX
    m = rx.search(name)
    if m:
        return name[:m.start()], m.group(1)
    return name, "filled" if cls == "Icons" else "outlined"


def allowed(glyph: str, family: str, fill: int, package: str, policy: str) -> Set[str]:
    if package == "material_symbols":
        return {"Symbols.%s%s" % (glyph, "" if family == "outlined" else "_" + family)}
    if fill == 0:
        return {"Icons.%s_outlined" % glyph}
    out = {"Icons.%s" % glyph}
    if policy == "family" and family in ("rounded", "sharp"):
        out.add("Icons.%s_%s" % (glyph, family))
    return out


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        return ""


def profile_icons(path: Optional[str]) -> Dict[str, str]:
    text = read_text(path) if path else ""
    m = re.search(r"^\s+icons:\s*\n((?:\s{4,}.*\n?)*)", text, re.M)
    out: Dict[str, str] = {}
    if m:
        for key in ("package", "fill_policy"):
            v = re.search(r"^\s*%s:\s*([\w-]+)" % key, m.group(1), re.M)
            if v:
                out[key] = v.group(1)
    return out


def package_root(root: str, name: str) -> Optional[str]:
    config = read_text(os.path.join(root, ".dart_tool", "package_config.json"))
    if not config:
        return None
    try:
        packages = json.loads(config).get("packages", [])
    except ValueError:
        return None
    base = os.path.join(root, ".dart_tool")
    for pkg in packages:
        if pkg.get("name") == name:
            uri = pkg.get("rootUri", "")
            path = unquote(urlparse(uri).path) if uri.startswith("file:") else os.path.normpath(os.path.join(base, uri))
            return path
    return None


def resolve_icons_dart(root: str) -> Optional[str]:
    candidates = []
    flutter_pkg = package_root(root, "flutter")
    if flutter_pkg:
        candidates.append(os.path.join(flutter_pkg, "lib", "src", "material", "icons.dart"))
    sdk = os.environ.get("FLUTTER_ROOT")
    if not sdk:
        exe = shutil.which("flutter")
        sdk = os.path.dirname(os.path.dirname(os.path.realpath(exe))) if exe else None
    if sdk:
        candidates.append(os.path.join(sdk, "packages", "flutter", "lib", "src", "material", "icons.dart"))
    return next((c for c in candidates if os.path.isfile(c)), None)


def resolve_symbols_dart(root: str) -> Optional[str]:
    pkg = package_root(root, "material_symbols_icons")
    path = os.path.join(pkg, "lib", "symbols.dart") if pkg else None
    return path if path and os.path.isfile(path) else None


def declared(path: Optional[str]) -> Optional[Set[str]]:
    return set(DECLARED.findall(read_text(path))) if path else None


def scope_files(root: str, files: Optional[List[str]]) -> List[str]:
    if files:
        return [f.replace(os.sep, "/") for f in files if f.endswith(".dart")]
    out = []
    for dirpath, dirnames, filenames in os.walk(os.path.join(root, "lib")):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            if name.endswith(".dart") and IN_SCOPE.search("/" + rel) and not GENERATED.search("/" + rel):
                out.append(rel)
    return sorted(out)


def code_usage(root: str, files: List[str]) -> List[Dict]:
    uses = []
    for rel in files:
        text = strip(read_text(os.path.join(root, rel)))
        for m in CONSTANT.finditer(text):
            glyph, variant = split_constant(m.group(1), m.group(2))
            uses.append({"constant": "%s.%s" % (m.group(1), m.group(2)), "glyph": glyph, "variant": variant,
                         "where": "%s:%d" % (rel, text.count("\n", 0, m.start()) + 1)})
    return uses


def parse_rows(design_text: str) -> Optional[List[Dict]]:
    block = section(design_text, ICONS_HEADINGS)
    if block is None:
        return None
    rows = []
    for r in table_rows(block):
        if len(r) < 5:
            continue
        fill = re.search(r"\d", r[3])
        gap = re.search(r"\bD-\d+\b", r[4])
        const = None if gap else CONSTANT.search(r[4])
        family = next((f for f in FAMILIES if f in r[2].lower()), "outlined")
        rows.append({"element": r[0], "glyph": r[1].strip("` "), "family": family,
                     "fill": int(fill.group(0)) if fill else 0,
                     "constant": "%s.%s" % (const.group(1), const.group(2)) if const else None,
                     "gap": gap.group(0) if gap else None})
    return rows


def check(rows: Optional[List[Dict]], uses: List[Dict], package: str, policy: str,
          icons_names: Optional[Set[str]], symbols_names: Optional[Set[str]]) -> List[Dict]:
    out: List[Dict] = []

    def add(kind: str, severity: str, message: str, where: str = "") -> None:
        item = {"kind": kind, "severity": severity, "message": message}
        if where:
            item["where"] = where
        out.append(item)

    if not rows:
        add("no-icons-table", "finding", "design.md has no Icons table with rows (| Element | Glyph | Family | FILL | Flutter constant | Source |)")
        return out
    if icons_names is None or (package == "material_symbols" and symbols_names is None):
        add("sdk-unverified", "warn", "icons.dart%s not found: constants are not checked against the SDK" %
            (" or material_symbols_icons" if package == "material_symbols" else ""))
    table_glyphs = set()
    for row in rows:
        glyph = row["glyph"]
        table_glyphs.add(glyph)
        ok = allowed(glyph, row["family"], row["fill"], package, policy)
        const = row["constant"]
        if const:
            cls, name = const.split(".", 1)
            if const not in ok:
                add("mapping-invalid", "finding", "%s: %s for %s FILL %d breaks the rule (expected %s)" %
                    (row["element"], const, row["family"].capitalize() or "?", row["fill"], " or ".join(sorted(ok))))
            names = icons_names if cls == "Icons" else symbols_names
            if names is not None and name not in names:
                add("constant-unknown", "finding", "%s: %s does not exist in the SDK/package: record a gap D-n" % (row["element"], const))
        expected = {const} if const else ok
        same_glyph = [u for u in uses if u["glyph"] == glyph]
        if not same_glyph:
            add("glyph-missing", "finding", "%s: glyph `%s` (%s) is not used in the files in scope" %
                (row["element"], glyph, row["gap"] or " / ".join(sorted(expected))))
            continue
        if row["gap"]:
            continue  # the variant waits for the gap's decision
        for use in same_glyph:
            if use["constant"] not in expected and use["constant"] not in ok:
                add("variant-mismatch", "finding", "%s: code uses %s, design.md says %s (%s, FILL %d)" %
                    (row["element"], use["constant"], " or ".join(sorted(expected)), row["family"].capitalize(), row["fill"]), use["where"])
    for use in uses:
        if use["glyph"] not in table_glyphs:
            add("icon-not-in-table", "warn", "%s is used but its glyph is not in the Icons table" % use["constant"], use["where"])
    return out


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("design")
    p.add_argument("--root", default=".")
    p.add_argument("--files", nargs="*")
    p.add_argument("--profile")
    p.add_argument("--package", choices=["material_icons", "material_symbols"])
    p.add_argument("--fill-policy", choices=["strict", "family"])
    p.add_argument("--icons-dart")
    p.add_argument("--symbols-dart")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--no-fail", action="store_true")
    a = p.parse_args(argv)
    root = os.path.abspath(a.root)
    if not os.path.isfile(a.design):
        print("not a file: %s" % a.design, file=sys.stderr)
        return 2
    prof = profile_icons(a.profile or os.path.join(root, ".flutter-forge", "profile.yaml"))
    package = a.package or prof.get("package") or "material_icons"
    policy = a.fill_policy or prof.get("fill_policy") or "strict"
    icons_dart = a.icons_dart or resolve_icons_dart(root)
    symbols_dart = a.symbols_dart or resolve_symbols_dart(root)
    files = scope_files(root, a.files)
    findings = check(parse_rows(read_text(a.design)), code_usage(root, files), package, policy,
                     declared(icons_dart), declared(symbols_dart))
    if a.format == "json":
        print(json.dumps({"files": len(files), "package": package, "fill_policy": policy, "icons_dart": icons_dart,
                          "findings": findings}, indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print("%s[%s/%s] %s" % (f["where"] + "  " if "where" in f else "", f["severity"], f["kind"], f["message"]))
        print("Icon check: %d file(s), package %s, %d finding(s)" % (len(files), package, sum(1 for f in findings if f["severity"] == "finding")))
    return 1 if any(f["severity"] == "finding" for f in findings) and not a.no_fail else 0


if __name__ == "__main__":
    sys.exit(main())
