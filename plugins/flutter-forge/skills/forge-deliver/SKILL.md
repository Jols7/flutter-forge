---
name: forge-deliver
description: Deliver a complete Flutter feature end to end with flutter-forge. The pipeline runs profile → requirement brief (Gate 1) → Figma design → API contract → class blueprint (Gate 2) → domain/data and presentation code → l10n → unit/widget tests → design fidelity check → Patrol E2E → independent code audit and security review (Gate 3) → approved fixes → traceability report and result.json. It works interactively or unattended (when called by an orchestrator), can run a subset of phases, and resumes interrupted runs from .flutter-forge/runs/<slug>/. Use it when the user asks to implement, build or "bajar" a full feature, flow or user story, gives a story plus a design and/or endpoints, says "implementa el flujo", "baja este requerimiento completo", "de la HU al código", "entrega el feature con pruebas y auditoría", or continues a previous run.
---

# forge-deliver

This skill orchestrates the other forge skills. It owns the run state, the gates and the
final report. Each phase is executed by its own skill, so a phase never re-implements another
skill's rules.

## Step 0 — Start or resume

1. **Mode.** Use `unattended` when the arguments or the orchestrator brief say
   `mode: unattended` (or "desatendido"). Otherwise use `interactive`.
2. **Explain level.** `explain: none | brief | full` from the brief (default `brief`), per
   `references/explain.md`. Collect `why[]` and `review_points[]` as you go, and record each
   gate decision when it is taken, not at the end.
3. **Accessibility switch.** `a11y: off | on` comes from the brief (`forge-requirements` sets it
   from the story or requirements); if absent, `accessibility.default` in the profile (default
   `off`). Record it in `state.json` and pass it to blueprint, presentation, tests and audit.
   With `off` no phase requires or reports semantics (ADR 0008). Test keys (BIT-012) are
   independent of it.
4. **Phases.** All of them by default. A brief can request a subset, e.g. `phases: [contract,
   blueprint]` or `[audit, security]`, and the phase table below says what each subset needs.
5. **Profile.** If `.flutter-forge/profile.yaml` is missing, run `forge-profile` first.
6. **Run folder.** The slug is the kebab-case feature name. In `.flutter-forge/runs/<slug>/`:
   - If `state.json` exists, **resume**. Read it, report the completed phases and the open
     gates, and continue from `next_phase`. Do not redo completed phases unless their inputs
     changed (for example, a new story version or a new contract).
   - Otherwise, create `state.json` from `references/run-state.md`.
7. **Baseline (new runs, optional).** Take `baseline_estimate_hours` from the brief. In
   interactive mode, if it is missing, ask once how many hours the work would take without the
   agent, and accept "no sé". Record it in `state.json` before the first phase. Never infer it.
8. If `.flutter-forge/overlays/forge-deliver.md` exists, read it; its rules win. Examples: phases
   to skip, extra gates, or the report language.

## Phases

| # | Phase | Skill | Needs | Writes | Gate |
|---|---|---|---|---|---|
| 1 | requirements | forge-requirements | story/description | `brief.md` (+`hu.md`) | **Gate 1** brief + gaps |
| 2 | design | forge-figma | Figma link/nodes (skip if none) | `design.md` | — |
| 3 | contract | forge-api-contract | collection/spec/pasted endpoints (skip if no data) | `contract.md`, fixtures | — |
| 4 | blueprint | forge-blueprint | brief (+ design, contract) | `blueprint.md` | **Gate 2** classes + test plan |
| 5 | data | forge-data-layer | blueprint, contract | code | — |
| 6 | presentation | forge-presentation | blueprint, design | code + cheap checks (analyze, responsive, icons) | — |
| 7 | l10n | forge-l10n | blueprint keys | ARB + generated | — |
| 8 | tests | forge-tests | blueprint test plan, fixtures | tests, `tests.md` | — |
| 9 | fidelity | forge-figma (verify, `../forge-figma/references/visual-verify.md`) | `design.md`, code, l10n done, fixtures/mocks of phase 8 (skip only as `skipped: no design`) | verdict per state in `design.md`, `refs/impl/` | — |
| 10 | e2e | forge-e2e | flow from brief; device + credentials; test keys from the blueprint | flow test | — |
| 11 | review | forge-audit + forge-security (via flutter-reviewer) | file list | `findings.md` | **Gate 3** which findings to fix |
| 12 | fix | owner skill of each finding | approved findings | code, re-run checks | — |
| 13 | report | this skill | everything | `report.md`, `result.json` | — |

Rules between phases:
- After each phase, update `state.json`: `completed`, `next_phase`, files and counts. The run
  must be resumable from any point in a new session.
- **When a phase starts,** append it to `phase_log` with the time from `date -u`. Every time in
  `state.json` comes from that command (`references/run-state.md`).
- **Cheap checks (end of 6, only when `design.md` exists).** Run analyze,
  `../forge-audit/scripts/check_responsive.py` and `../forge-figma/scripts/check_icons.py` on the files
  written, and fix what they report before leaving the phase. Nothing more: the full comparison with the
  design lives in phase 9, once the texts (phase 7) and the fixtures and mocks (phase 8) exist.
- **Fidelity (9) is mandatory when `design.md` exists.** Follow
  `../forge-figma/references/visual-verify.md`: three layers (static, visual render per state, responsive
  matrix over every state), one verdict per state in `design.md` § Accepted differences and verdict, and
  the `design` block in `state.json` and `result.json`. It needs no device, so it never waits for e2e.
  - No `design.md` → record `fidelity: skipped` with the reason `no design`; never skip it silently.
  - `flutter test` cannot run (no SDK, no project build) → the verdict is `unverified`, never `pass`;
    the static layer still runs and its defects still count.
  - `fail` → go back **once** to the owner: `forge-presentation` for layout and icons, `forge-l10n` for
    texts. Re-run the tests of the files touched, then repeat phase 9. If a defect persists, record it with
    its owner and continue: the reviewer reads it and Gate 3 decides.
  - No gate: interactive and unattended runs behave the same.
  - Copy conflict between the design and the story: the story wins (forge-figma's rule); record it in
    `design.md` § Differences design ↔ story as an accepted difference, not a defect.
- **Tests failing (8 and 10).** Fix and re-run, up to 3 cycles per failure (the rule in
  `forge-tests`), and count each cycle in `retries`. After that, continue to the review and mark
  the run `status: failing-tests`. Never hide a failure.
- **E2E prerequisites missing** (no device or no credentials), or the runner exits `4` (no
  device) or `5` (device prompt loop). The test stays written and is marked `pending-run` with
  the reason. Unattended runs never ask which device to use. The run still completes.
- **Scope guard.** Only what the brief and blueprint list gets built. Bugs found elsewhere go
  to the report's **Observations** and are not fixed.

## Gates

| Gate | Interactive | Unattended |
|---|---|---|
| 1 brief | Show the brief and all gaps in one message; wait | Blocking gaps → `status: blocked`, stop with questions; non-blocking → continue with placeholders |
| 2 blueprint | Show the file plan, classes, open decisions and test plan; wait | Continue; record assumptions |
| 3 findings | Show the summary + list; the person picks the ids to fix (default: all critical/high) | Fix critical and high automatically; defer the rest |

Record each answer in `state.json` (`gates`, with `changed` when the person altered what you
proposed), and in the brief's or blueprint's **Decisions**, with the date.

## Review (phase 11): independent when possible

- **Main session** (you can launch agents): start the `flutter-reviewer` agent and give it
  the project path, the run folder, the scope (the run's file list) and `kind: both`. Wait
  for its result. It writes `findings.md`.
- **Running as a subagent** (no agent tool): run `forge-audit`, then `forge-security`, inline.
  Set `review.independent: false` in `result.json`, and recommend that the orchestrator run
  `flutter-reviewer` separately.

## Fix (phase 12)

For each approved finding, apply the fix with its owner skill's rules. Then:
1. re-run analyze;
2. re-run the tests of the affected files;
3. re-run the specific check that found it (`check_layers`, `scan_secrets`,
   `check_platform_config`);
4. if the fix touched presentation files and `design.md` exists, re-run the cheap fidelity checks:
   `../forge-figma/scripts/check_icons.py`, `../forge-figma/scripts/check_copy.py` and the static
   comparison (`../forge-figma/references/visual-verify.md` § 1). Render again (§ 2) only when the fix
   changed layout. Update the verdict in `design.md` and the `design` block if it changed.

Mark each finding `fixed` / `wontfix` (with the reason) / `deferred`. Do **not** re-run the
whole review unless the fixes were broad, meaning they touched more than ~30 % of the scope.

## Report (phase 13)

- Write `report.md` from `references/report-template.md`, in the profile's
  `requirements.language`. It covers:
  - AC → implementation → test traceability;
  - the design mapping, the fidelity verdict per state (with accepted differences and open defects)
    and the responsive check;
  - the files;
  - the mocked routes;
  - tests and coverage;
  - findings and their status;
  - open gaps, assumptions and observations;
  - **Por qué** and **Dónde revisar** at the brief's `explain` level (`references/explain.md`).
- Write `result.json` following `references/result.schema.json`. This is what
  orchestrators read. It includes `why[]` and `review_points[]` (empty when `explain: none`).
- **Git.** Never commit, push or open PRs unless the person asked, or the orchestrator brief
  sets `git: commit` / `git: pr`. Then follow `references/git-conventions.md`:
  - Conventional Commits with scope `mobile`;
  - a `<type>/<HU>-<slug>` branch;
  - for `pr`, a PR body with *Qué / Por qué / Dónde revisar*;
  - the outcome recorded in `result.json.git`.

  Otherwise, put the proposed commit message in `proposed_commit` and do nothing.

## Context discipline

- Each phase loads its own skill and only the references it needs. The run files carry state
  from phase to phase, so you don't need to keep it in context.
- Do not paste whole files into messages. Point to paths.
- Before a long implementation, if the session is already long, write `state.json` and tell
  the person they can resume in a fresh session with "continúa el run <slug>".

## Anti-patterns

| ❌ Don't | ✅ Do | Why |
|---|---|---|
| Start coding before Gate 1/2 in interactive mode | Brief and blueprint approved first | Rework is the most expensive outcome |
| Ask questions in unattended mode | Decide with recorded assumptions, or stop as `blocked` | Orchestrators can't answer |
| Review your own code inline when an independent reviewer is available | `flutter-reviewer` | Self-review confirms its own reasoning |
| Fix everything the review found without asking | Gate 3 (or only critical/high when unattended) | The person decides the scope |
| Re-run every phase on resume | Continue from `next_phase` | Time and context |
| Report "done" with failing or unrun tests | `status: failing-tests` / `pending-run` with output | Honest status |
| Close a run with `fidelity: null`, or `pass` without rendering | Phase 9 always records a verdict: `skipped: no design`, `unverified` without SDK | A design nobody compared is not a pass |
| Loop presentation ↔ fidelity until it passes | One return to the owner, then report the defect | Gate 3 decides the rest |
| Commit or push by default | Propose the message; act only when asked or authorized | Git actions are the person's call |
| "Por qué: implemented the feature" / "Dónde revisar: all files" | Concrete decisions with alternatives; `file:line` with a reason | The person reviews where the risk is, not everything |

## Finish

End with:
- the `report.md` path, with its summary: status, ACs covered, tests, verdict and open gaps;
- the `result.json` path;
- the next step that the person must decide: answer gaps, approve fixes, or commit.

In interactive mode, add one line: once the run's sessions are closed,
`/flutter-forge:forge-metrics <slug>` reports what it cost. Do not run it from here; a session's
official cost exists only after it closes.
