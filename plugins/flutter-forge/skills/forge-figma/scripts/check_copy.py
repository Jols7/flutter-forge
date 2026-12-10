#!/usr/bin/env python3
"""Compare the Copy table of a forge-figma `design.md` with the base ARB of the project.

Usage: check_copy.py DESIGN_MD [--root PROJECT] [--arb FILE] [--profile PROFILE.yaml]
                     [--files F ...] [--format text|json] [--no-fail]

The Copy table (`references/design-template.md`) has one row per visible text and state:
`| Node | State | Figma text | ARB key | Source |`. Texts come from the design context's text nodes;
dynamic parts are written as `{placeholder}`. Source is `Figma`, or `HU "<story text>"` when the story
wins: the ARB is then compared with the quoted story text.

  key-missing       the row names an ARB key that the base ARB does not have        [finding]
  text-mismatch     the ARB value of the key differs from the expected text          [finding]
  text-not-in-arb   a row with no key whose text is no value of the ARB              [finding]
  key-unfilled      a row with no key whose text exists under some key (fill it)     [warn]
  row-no-text       a row with a key but no text                                     [warn]
  key-not-in-table  a key used by the files in scope (--files) that no row lists:
                    the code shows a text the design does not specify               [warn]
  no-copy-table     design.md has no Copy section or it has no row                  [finding]

Comparison: whitespace collapsed, curly quotes and the ellipsis character normalized, every
placeholder `{x}` (and an ICU `#`) reduced to `{}`. Case and punctuation count. When an ARB value is a
whole ICU plural/select message, each branch is a candidate (an ICU message inside other text is
compared as a whole).

Base ARB: --arb, else the profile's `l10n.pipeline` (or, with no profile, the project's config):
  gen-l10n    `l10n.yaml` `arb-dir` + `template-arb-file`, else `l10n.arb_dir` + `app_<template_locale>.arb`
  intl_utils  `l10n.arb_dir` (default lib/l10n) + `intl_<template_locale or flutter_intl main_locale>.arb`
Same output convention as forge-audit's check_responsive.py. Read-only, stdlib only (Python 3.9+).
Exit 1 when a [finding] exists (unless --no-fail); 2 when the design or the ARB cannot be found.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

COPY_HEADINGS = ("copy", "textos", "texts", "copys")
NO_KEY = {"", "—", "-", "–", "n/a", "tbd"}
QUOTED = re.compile(r"[\"“«]([^\"”»]+)[\"”»]")
ACCESSOR = re.compile(r"\b(?:l10n|loc|strings|t|context\.l10n|AppLocalizations\.of\(\s*\w+\s*\)!?|S\.of\(\s*\w+\s*\)|S\.current)\s*\.\s*([a-z]\w*)")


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


def normalize(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("…", "...")
    text = re.sub(r"[‘’]", "'", re.sub(r"[“”]", '"', text))
    text = re.sub(r"\{[^{}]*\}", "{}", text)
    return re.sub(r"\s+", " ", text).strip()


def icu_branches(value: str) -> List[str]:
    """Candidates of an ICU plural/select message: each branch's text; else the value itself."""
    m = re.match(r"^\s*\{\s*\w+\s*,\s*(?:plural|select|selectordinal)\s*,(.*)\}\s*$", value, re.S)
    if not m:
        return [value]
    body, out, i = m.group(1), [], 0
    while i < len(body):
        start = body.find("{", i)
        if start < 0:
            break
        depth, j = 0, start
        while j < len(body):
            depth += {"{": 1, "}": -1}.get(body[j], 0)
            if depth == 0:
                break
            j += 1
        out.append(body[start + 1:j].replace("#", "{}"))
        i = j + 1
    return out or [value]


def cell_text(cell: str) -> str:
    return cell.strip().strip("`").strip()


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def yaml_value(text: str, key: str) -> Optional[str]:
    m = re.search(r"^\s*%s:\s*['\"]?([^'\"#\n]+?)['\"]?\s*(?:#.*)?$" % re.escape(key), text, re.M)
    return m.group(1).strip() if m else None


def profile_block(text: str, block: str) -> str:
    m = re.search(r"^%s:\s*\n((?:[ \t]+.*\n?|\s*\n)*)" % re.escape(block), text, re.M)
    return m.group(1) if m else ""


def find_arb(root: str, profile: Optional[str]) -> Tuple[Optional[str], str]:
    """The base (template) ARB: the profile's pipeline first, then the project's own l10n config."""
    l10n_yaml = read_text(os.path.join(root, "l10n.yaml"))
    prof = profile_block(read_text(profile or os.path.join(root, ".flutter-forge", "profile.yaml")), "l10n")
    intl = profile_block(read_text(os.path.join(root, "pubspec.yaml")), "flutter_intl")
    pipeline = yaml_value(prof, "pipeline") if prof else ("gen-l10n" if l10n_yaml else "intl_utils" if intl else None)
    if pipeline == "gen-l10n":
        arb_dir = yaml_value(l10n_yaml, "arb-dir") or yaml_value(prof, "arb_dir") or "lib/l10n"
        template = yaml_value(l10n_yaml, "template-arb-file") or "app_%s.arb" % (yaml_value(prof, "template_locale") or "en")
        return os.path.join(root, arb_dir, template), "gen-l10n (%s)" % ("l10n.yaml" if l10n_yaml else "profile")
    if pipeline == "intl_utils":
        arb_dir = yaml_value(prof, "arb_dir") or "lib/l10n"
        locale = yaml_value(prof, "template_locale") or yaml_value(intl, "main_locale") or "en"
        for candidate in (locale, locale.split("_")[0]):
            path = os.path.join(root, arb_dir, "intl_%s.arb" % candidate)
            if os.path.exists(path):
                return path, "intl_utils"
        return os.path.join(root, arb_dir, "intl_%s.arb" % locale), "intl_utils"
    return None, "no l10n pipeline (profile l10n.pipeline, l10n.yaml or flutter_intl)"


def load_arb(path: str) -> Dict[str, str]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return {k: v for k, v in data.items() if not k.startswith("@") and isinstance(v, str)}


def used_keys(root: str, files: List[str], keys: Dict[str, str]) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for rel in files:
        text = read_text(os.path.join(root, rel))
        for m in ACCESSOR.finditer(text):
            if m.group(1) in keys and m.group(1) not in found:
                found[m.group(1)] = "%s:%d" % (rel, text.count("\n", 0, m.start()) + 1)
    return found


def check(design_text: str, arb: Dict[str, str], used: Optional[Dict[str, str]] = None) -> List[Dict]:
    out: List[Dict] = []

    def add(kind: str, severity: str, message: str, row: Optional[List[str]] = None) -> None:
        item = {"kind": kind, "severity": severity, "message": message}
        if row:
            item["node"], item["state"] = row[0], row[1]
        out.append(item)

    block = section(design_text, COPY_HEADINGS)
    rows = [r for r in table_rows(block or "") if len(r) >= 4]
    if not rows:
        add("no-copy-table", "finding", "design.md has no Copy table with rows (| Node | State | Figma text | ARB key | Source |)")
        return out
    by_value: Dict[str, List[str]] = {}
    for key, value in arb.items():
        for candidate in icu_branches(value):
            by_value.setdefault(normalize(candidate), []).append(key)
    listed = set()
    for row in rows:
        text, key = cell_text(row[2]), cell_text(row[3])
        source = row[4] if len(row) > 4 else "Figma"
        quoted = QUOTED.search(source) if source.strip().upper().startswith(("HU", "STORY", "HISTORIA")) else None
        expected = quoted.group(1) if quoted else text
        has_key = key.lower() not in NO_KEY
        if has_key:
            listed.add(key)
        if not text and has_key:
            add("row-no-text", "warn", "row %s/%s lists key `%s` but no text" % (row[0], row[1], key), row)
            continue
        if not has_key:
            keys = by_value.get(normalize(expected))
            if keys:
                add("key-unfilled", "warn", "\"%s\" exists in the ARB as `%s`: fill the key column" % (expected, keys[0]), row)
                listed.update(keys)
            else:
                add("text-not-in-arb", "finding", "\"%s\" (%s/%s) is not in the ARB" % (expected, row[0], row[1]), row)
            continue
        if key not in arb:
            add("key-missing", "finding", "key `%s` (\"%s\") is not in the ARB" % (key, expected), row)
            continue
        if normalize(expected) not in [normalize(c) for c in icu_branches(arb[key])]:
            add("text-mismatch", "finding", "`%s`: ARB \"%s\" vs %s \"%s\"" % (key, arb[key], "story" if quoted else "design", expected), row)
    for key, where in sorted((used or {}).items()):
        if key not in listed:
            add("key-not-in-table", "warn", "`%s` is shown by the code (%s) but no Copy row lists it" % (key, where))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("design")
    p.add_argument("--root", default=".")
    p.add_argument("--arb")
    p.add_argument("--profile")
    p.add_argument("--files", nargs="*")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--no-fail", action="store_true")
    a = p.parse_args(argv)
    root = os.path.abspath(a.root)
    if not os.path.isfile(a.design):
        print("not a file: %s" % a.design, file=sys.stderr)
        return 2
    arb_path, origin = (os.path.abspath(a.arb), "--arb") if a.arb else find_arb(root, a.profile)
    if not arb_path or not os.path.isfile(arb_path):
        print("base ARB not found (%s): pass --arb" % (arb_path or origin), file=sys.stderr)
        return 2
    arb = load_arb(arb_path)
    files = [f for f in (a.files or []) if f.endswith(".dart")]
    findings = check(read_text(a.design), arb, used_keys(root, files, arb) if files else None)
    if a.format == "json":
        print(json.dumps({"arb": os.path.relpath(arb_path, root), "arb_source": origin, "findings": findings}, indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print("[%s/%s] %s" % (f["severity"], f["kind"], f["message"]))
        print("Copy check: %s (%s), %d finding(s)" % (os.path.relpath(arb_path, root), origin,
                                                    sum(1 for f in findings if f["severity"] == "finding")))
    return 1 if any(f["severity"] == "finding" for f in findings) and not a.no_fail else 0


if __name__ == "__main__":
    sys.exit(main())
