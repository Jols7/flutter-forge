---
type: llm
weight: 2
---

The answer follows forge-deliver's fidelity phase:
- Fidelity is its own mandatory phase **after tests and before e2e** (phase 9 of 13: fidelity, e2e, review, fix, report). Reasons: it needs l10n and the test fixtures/mocks, it needs no device (so a pending e2e does not block it), and it runs before review so Gate 3 sees corrected code.
- It runs the three layers of `visual-verify.md` (static with Copy and Icons checks, a throwaway render per state compared with its capture, and the responsive matrix over every state) and writes a verdict per state.
- A `fail` goes back **once** to the owner (`forge-presentation` for the icon, `forge-l10n` for the text), re-runs the tests of the touched files and repeats the phase; a defect that persists is recorded with its owner and the run continues to review. There is no gate and the unattended run does not ask.
- Without an SDK the verdict is `unverified` (never `pass`); without `design.md` it is recorded as `skipped: no design`, never silently omitted.
