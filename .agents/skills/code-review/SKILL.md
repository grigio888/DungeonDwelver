---
name: code-review
description: "Architectural review of written code: coding standards, SOLID, testability, performance."
---

# Code Review

## Arguments

`<file(s)>`: one or more source files to review. Optional `--design <doc-path>`: the design doc whose Acceptance Criteria the code must meet (e.g. `docs/design/<slug>.md`).

Ask with the question tool when a needed input is missing. Never assume an answer.

## Insufficient input — check this before producing any report

**If the inputs this skill needs do not exist, the answer is "could not run" — not a filled-in report.** Check first, and stop if the check fails.

1. List the inputs this skill reads: target files, the design doc (if given), `AGENTS.md`, `docs/ARCHITECTURE.md`, ADRs (if any), test results (if any).
2. For each, record `FOUND` or `ABSENT`. Do not assume presence.
3. If an input a section needs is ABSENT, that section is **`NOT ASSESSED — NO DATA`**. Do not estimate it or infer it from a neighbouring file.
4. If every required input is ABSENT, stop and report `NOT ASSESSED — NO DATA` as the whole verdict. Name what was missing.

**Absence of evidence is never evidence of absence.** A scan that finds nothing because there was nothing to scan has verified nothing. Say which happened.

---

## Phase 1: Load Target Files

Read each target file in full. Read `AGENTS.md` for project conventions and `docs/ARCHITECTURE.md` for shared structure (scene flow, signals, save format, randomness, module ownership).

---

## Phase 2: Engine

The engine is Godot 4 (GDScript). Load the matching skills before judging code: `godot-gdscript` for `.gd` files, `godot-signals-groups` for signal wiring, `godot-nodes-scenes` for scene structure, `godot-shaders` for `.gdshader`, and `godot-ui-control` for UI.

Repo conventions to enforce from `AGENTS.md`:
- No autoloads.
- No InputMap actions.
- Scenes pass dictionaries and use direct signals.

If a file type has no matching skill here, record `Engine validation: UNVERIFIED — no skill for <type>`.

---

## Phase 3: ADR Compliance Check

Search for ADR references, in priority order:
1. The design doc given with `--design`
2. Header comments at the top of each target file
3. Commit messages for these files, if git is available (`git log --oneline -- <file>`)

Look for `ADR-NNNN` or `docs/architecture/adr-` (either case).

If none are found, record: "No ADR references found — ADR compliance check skipped." This repo has no ADR folder yet, so that is the expected result.

For each referenced ADR, read only its `## Decision` and `## Consequences` sections (find headings with Grep, pattern `^## `, then Read those ranges). A referenced ADR that is missing or unreadable makes this check `NOT ASSESSED — [ADR] could not be read`.

Classify deviations:
- **ARCHITECTURAL VIOLATION** (BLOCKING): uses a pattern the ADR explicitly rejects
- **ADR DRIFT** (WARNING): diverges from the chosen approach without a forbidden pattern
- **MINOR DEVIATION** (INFO): small difference that does not change the architecture

---

## Phase 4: Standards Compliance

Identify the system category (engine, gameplay, AI, networking, UI, tools) and check:

- [ ] Public functions and classes have doc comments
- [ ] Cyclomatic complexity under 10 per function
- [ ] No function exceeds 40 lines (excluding data declarations)
- [ ] Dependencies are injected or passed in (no global state for game state)
- [ ] Configuration values come from data (Resources, `.tres`, JSON), not literals
- [ ] Systems expose interfaces, not concrete dependencies

---

## Phase 5: Architecture and SOLID

**Architecture:**
- [ ] Correct dependency direction (core does not depend on UI)
- [ ] No circular dependencies between modules
- [ ] UI does not own game state
- [ ] Signals used for cross-system communication
- [ ] Consistent with patterns already in the codebase

**SOLID:**
- [ ] Single Responsibility: one reason to change per class
- [ ] Open/Closed: extendable without modification
- [ ] Liskov Substitution: subtypes substitutable for base types
- [ ] Interface Segregation: no fat interfaces
- [ ] Dependency Inversion: depends on abstractions where it helps

---

## Phase 6: Game-Specific Concerns

- [ ] Frame-rate independence (delta used for every per-frame movement, timer, rate)
- [ ] No allocations in per-frame code (`_process`, `_physics_process`)
- [ ] Null and freed-instance handling (`is_instance_valid` when a node is held across frames)
- [ ] Signals connected once and disconnected when the listener goes first
- [ ] Resource cleanup (no leaks, `queue_free` where needed)

Each finding names file and line and quotes the code, or gives the input that triggers it. Check a suspected defect by enumerating its inputs before calling it a defect.

---

## Phase 7: Engine Review and Testability

### Engine review (one helper)

Use the `orchestrator` agent to start **one** helper: `godot-qa`, with a fresh context. Give it:
- `files`: every target file, with its type (code, shader, UI, scene)
- `lens`: the file `references/lens-engine.md` in this skill's folder. The helper reads it; do not load it here
- `engine`: Godot 4
- `return`: `status` (done / blocked / not_assessed), `conclusion`, `evidence` (per finding: file:line, quoted code, why), `confidence`, `caveats`

The helper writes no files. Check its result has all those fields. An empty or malformed result means the engine review did not run.

> **Verify every engine finding before reporting it.** For each finding, record:
> - **File and line**
> - **Evidence**: quoted code, or the concrete input or state that triggers it
> - **Confidence**: `VERIFIED` (you checked it) or `UNVERIFIED — helper claim` (you could not)
>
> Report an unverifiable finding as unverified or drop it. Never promote it to a defect on confident wording alone. Reviewers are reliable at deriving code and unreliable at diagnosing existing code.

### Testability (do this yourself)

If `--design` was given, check the code against that doc's Acceptance Criteria:
- [ ] Are test hooks and interfaces reachable (not hidden behind private access)? Name any method a test would need that is hidden.
- [ ] Does each acceptance criterion map to a testable code path? Name any that do not.
- [ ] Is any criterion untestable as implemented (hardcoded values, no seam for injection)?
- [ ] Does the code add edge cases the criteria do not cover?
- [ ] Are there observable side effects that should have a test?

For visual and feel criteria, state the manual check and whether the required state is reachable.

Test runs follow the project pattern: `godot --headless --path . --script res://tests/test_<name>.gd` (exit 0 is pass). Report whether a test exists; do not write one in this skill.

---

## Phase 8: Output Review

```
## Code Review: [File/System Name]

### Engine Review: [NOT ASSESSED / CLEAN / ISSUES FOUND]
[Findings with confidence tags, or "Engine review did not run: <reason>".]

### Testability: [N/A — no --design given / TESTABLE / GAPS / BLOCKING]
[Hooks, coverage gaps, untestable paths, new edge cases.]

### ADR Compliance: [NOT ASSESSED / NO ADRS FOUND / COMPLIANT / DRIFT / VIOLATION]
[Each ADR checked, result, deviations with severity.]

### Standards Compliance: [X/6 passing]
[Failures with line references.]

### Architecture: [NOT ASSESSED / CLEAN / MINOR ISSUES / VIOLATIONS FOUND]

### SOLID: [NOT ASSESSED / COMPLIANT / ISSUES FOUND]

### Game-Specific Concerns
[Issues found in Phase 6.]

### Positive Observations
[What is done well. Always include.]

### Required Changes
[Must-fix before approval. ARCHITECTURAL VIOLATIONs always appear here.]

### Suggestions
[Nice-to-have.]

### Verdict: [NOT ASSESSED / APPROVED / APPROVED WITH SUGGESTIONS / CHANGES REQUIRED]
```

Choose the verdict, first match wins:
- **CHANGES REQUIRED**: anything under Required Changes.
- **NOT ASSESSED**: nothing to review (the no-data path), the engine review did not run, or any section reads `NOT ASSESSED`. Name which. A review that skipped the engine check has not approved the code.
- **APPROVED WITH SUGGESTIONS**: only Suggestions.
- **APPROVED**: no required changes and no suggestions.

`NO ADRS FOUND` is not NOT ASSESSED. With no ADR to check, it does not block approval.

This skill writes no files.

---

## Phase 9: Next Steps

Ask with the question tool. Prompt: "Code review complete — verdict: [verdict]. How would you like to proceed?" Options by verdict:

- **APPROVED**: `[A] Mark the story done` / `[B] Stop here`
- **APPROVED WITH SUGGESTIONS**: `[A] Apply the suggestions, then mark done` / `[B] Mark done now, suggestions noted` / `[C] Stop here`
- **CHANGES REQUIRED**: `[A] Fix the issues and re-run the review` / `[B] Stop here`
- **NOT ASSESSED**: `[A] Fix what stopped the review and re-run` / `[B] Stop here`

If an ARCHITECTURAL VIOLATION is found:
- If it contradicts an existing ADR, fix the code to comply with that ADR. If the design has changed, revise the ADR; do not write a competing one.
- If no ADR covers the pattern, write one that records the correct approach, then fix the code.
