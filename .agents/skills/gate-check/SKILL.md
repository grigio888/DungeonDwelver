---
name: gate-check
description: "Ready to advance between development stages? PASS/CONCERNS/NOT ASSESSED/FAIL with blockers and required artifacts. 'Can we move to production?'"
---

# Gate Check

Checks whether the project is ready to move to the next stage. It reports a verdict and the blockers. It never changes files, and it never writes a stage marker: this repo has no stage file.

Use `/scope-check` for scope creep and `design-review` for a single design doc. This skill is for stage transitions only.

## Arguments

- `<gate>`: one of `systems-design`, `technical-setup`, `pre-production`, `production`, `polish`, `release`. Optional. If missing, infer the current stage from the GDD feature index (see "Infer the stage") and confirm it with the question tool before running.
- `--review full|lean|solo`: `full` and `lean` run the `orchestrator` design check in step 4. `solo` skips it. Default `lean`.

Ask with the question tool when the gate is unclear. Never assume an answer.

## Stages

1. Concept
2. Systems Design
3. Technical Setup
4. Pre-Production
5. Production
6. Polish
7. Release

A gate is the move from one stage to the next. Six gates exist, named above by the stage they enter.

## Infer the stage

Read `docs/GDD.md` feature index. Use the lowest stage whose gate is not yet passed:
- no pillars in the Pillars section: Concept
- any feature status `idea` or `designed` remaining among MVP features: Systems Design
- no `docs/ARCHITECTURE.md`, or it has no module map: Technical Setup
- MVP features `implemented`, no milestone test passing: Pre-Production
- MVP features all `implemented`, not yet polished: Production
- open Polish items or unresolved risks in the GDD: Polish

Present the inferred stage and gate. Ask for confirmation.

---

## Gate checks

Each check is `REQUIRED` (fails the gate if missing) or `ADVISORY` (becomes a CONCERNS note).

### Gate: Systems Design (Concept → Systems Design)
- REQUIRED: `docs/GDD.md` has Summary, Pillars (at least 3), Core loop, and Feature index.
- REQUIRED: every `[ASSUMPTION]` in the GDD is either confirmed or listed under Open questions.
- ADVISORY: a Dependency or Scope column, or an explicit non-goals line, in the Summary table.

### Gate: Technical Setup (Systems Design → Technical Setup)
- REQUIRED: every feature in the index at `designed` or later has `docs/design/<slug>.md`.
- REQUIRED: each design doc's `**Status:**` line equals its index row status.
- REQUIRED: each design doc has Rules and Acceptance Criteria sections with real content (not placeholders).
- REQUIRED: run `design-review` on each doc with `--review lean`. No doc returns a revision verdict. `NOT ASSESSED` blocks.
- REQUIRED: `python3 .agents/skills/game-docs/scripts/check_docs.py docs` reports zero errors.

### Gate: Pre-Production (Technical Setup → Pre-Production)
- REQUIRED: `docs/ARCHITECTURE.md` has Stack, Module map, Cross-cutting conventions, and Testing sections.
- REQUIRED: the GDD Engine row names an exact engine version.
- REQUIRED: the main scene loads headless with no errors: `godot --headless --path . --quit-after 60`. Use `NOT ASSESSED` if `godot` is not on PATH.
- ADVISORY: open risks in the GDD have an owner or a planned fix.

### Gate: Production (Pre-Production → Production)
- REQUIRED: each Milestone in the GDD has its named test files present, and each one exits 0: `godot --headless --path . --script res://tests/<name>.gd`.
- REQUIRED: a screenshot of the playable core loop exists in `screenshots/`, captured by a script in `tests/` (pattern: `tests/capture_world_map.gd`). Its date is after the last change to the scene it shows.
- ADVISORY: each risk named in the GDD has a test or a note.

### Gate: Polish (Production → Polish)
- REQUIRED: every MVP feature in the index is `implemented`. No feature is `in progress`.
- REQUIRED: every feature in the index has a test in `tests/` or a screenshot that covers it. Name any that do not.
- REQUIRED: every change since the last gate has a dated line in the GDD change log, and any design change has a Decisions row.
- ADVISORY: items on the feature index marked `later` are listed as out of scope for this release.

### Gate: Release (Polish → Release)
- REQUIRED: all test files named in any Milestone exit 0 in one headless run.
- REQUIRED: no `[ASSUMPTION]` remains unconfirmed in the GDD.
- REQUIRED: every open question in the GDD is answered or moved to Decisions.
- REQUIRED: a fresh screenshot exists for every scene listed in `docs/ARCHITECTURE.md` Module map.
- ADVISORY: `docs/GDD.md` Summary still matches the shipped build's scope.

---

## Steps

1. **Read the gate's checklist** above. Check only this gate's items.
2. **Check every REQUIRED item by hand.** Use Read, Grep, and Glob. For tests and the headless run, use the shell. Record each as `PASS`, `FAIL`, or `NOT ASSESSED — <reason>`. Never mark an item PASS without checking it.
3. **Run the checks that need Godot.** If `godot` is not available, mark every such item `NOT ASSESSED — godot not on PATH`. Do not guess the result.
4. **Design check** (`--review full` or `lean` only). Spawn the `orchestrator` subagent with the gate name, the GDD path, the design doc paths, and the question: "Does the project meet the pillars and the gate's intent?" It picks `game-designer`. Include its finding, tagged `[game-designer]`. If the orchestrator has no suitable agent, report `NOT ASSESSED — no design agent`.
5. **Verdict.** First match wins:
   - **FAIL**: any REQUIRED item FAIL.
   - **NOT ASSESSED**: any REQUIRED item NOT ASSESSED, or the design check did not run when required.
   - **CONCERNS**: all REQUIRED items PASS, and some ADVISORY items fail or are missing.
   - **PASS**: everything passes.

   A NOT ASSESSED item never counts as PASS.

---

## Output

```
## Gate Check: [Stage] → [Next Stage]
Review depth: [full / lean / solo] · Inferred or given: [inferred / given]
Hand-checked: [every item checked by reading, not by a script]

### REQUIRED
- [PASS/FAIL/NOT ASSESSED] [item] — [evidence: file:line, or the command and its exit code]

### ADVISORY
- [PASS/FAIL/NOT ASSESSED] [item] — [evidence]

### Design check
[game-designer finding, or "not run: <reason>"]

### Blockers
[Each FAIL or NOT ASSESSED REQUIRED item, with the fix or the check that would clear it.]

### Verdict: [PASS / CONCERNS / FAIL / NOT ASSESSED]
```

Do not write a file. Do not change the GDD index or any design doc status.

## Next step

Ask with the question tool. Prompt: "Gate verdict: [verdict]. What next?"

- **PASS**: `[A] Advance: I record the new stage in the GDD change log (writes one line)` / `[B] Stop here`
- **CONCERNS**: `[A] Accept the listed risks and advance (writes one change-log line that lists them)` / `[B] Fix the advisory items first` / `[C] Stop here`
- **FAIL** or **NOT ASSESSED**: `[A] Fix the blockers, then re-run this gate` / `[B] Stop here`

On `[A]` in PASS or CONCERNS, ask once more before writing. Then add one line to the GDD change log with the date, the gate, the verdict, and any accepted risks. Do not edit any other file.
