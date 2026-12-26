---
name: scope-check
description: "Scope creep check — current scope versus the original plan. Flags additions, quantifies bloat, recommends cuts. 'Any scope creep?' Finishing a game from its brief is /cut's."
---

# Scope Check

This skill is read-only. It reports findings and writes no files.

Compares the original planned scope against the current state to detect, quantify, and triage scope creep.

**Argument:** the whole argument string: a feature slug (e.g. `card-battle`), `milestone-1` / `M1`, or `mvp` for the whole Scope column marked `MVP` in `docs/GDD.md`.

---

## Phase 1: Find the Original Plan

Locate the baseline for the argument:

- **Feature slug** → `docs/design/<slug>.md`. The baseline items are its Rules and Acceptance Criteria.
- **Milestone** (`M1`, `milestone-1`) → the matching line in the Milestones section of `docs/GDD.md`. The baseline items are the features and tests it names.
- **`mvp`** → every feature in the `docs/GDD.md` Feature index whose Scope is `MVP`.

If the baseline is not found, report the missing file and stop. Do not proceed without a baseline.

Read a design doc by section: find the headings with Grep (pattern `^#`, content mode), then Read those ranges with offset and limit.

---

## Phase 2: Read the Current State

Check what has actually been built or is in progress:

- Find the code for the feature. Use Glob and Grep on `scripts/`, `scenes/`, and `tests/`. Match on the feature's own names from its design doc.
- Read git history if the repo has it: `git log --oneline -- <paths>` for those files, or `git log --oneline --since=<date>`.
- Grep for `TODO` and `FIXME` in those files. These mark unfinished additions.
- Read the feature's Status line and the GDD index row. A status of `in progress` means work is ongoing.

Count only items you can point to in code, tests, or commits. Do not count items you only guess at.

---

## Phase 3: Compare Original vs Current Scope

Produce the comparison report:

```markdown
## Scope Check: [Feature / Milestone / MVP]
Generated: [Date]

### Original Scope
[Items from the baseline, numbered]

### Current Scope
[Items with evidence: file path, commit, or test name]

> **If Phase 4 returns NOT ASSESSED, do not render the numeric block below.**
> Replace the counts and the Bloat Score with
> `[Baseline | Current state] unusable — see verdict` (whichever side could not
> be read), and give the reason. A rendered `Original items: 0 / Net scope change: 0%`
> above a NOT ASSESSED verdict reads as "on track". Readers trust a number over a caveat.

### Scope Additions (not in original plan)
| Addition | Evidence | Justified? | Effort |
|----------|----------|------------|--------|
| [item] | [path, commit, or test] | [Yes / No / Unclear] | [S / M / L] |

### Scope Removals (in original but dropped)
| Removed Item | Reason | Impact |
|--------------|--------|--------|
| [item] | [why, from the design doc or commit] | [what is affected] |

### Bloat Score
- Original items: [N]
- Current items: [N]
- Items added: [N] (+[X]%)
- Items removed: [N]
- Net scope change: [+/-N] ([X]%)

### Risk Assessment
- **Schedule Risk**: [Low / Medium / High] — [explanation]
- **Quality Risk**: [Low / Medium / High] — [explanation, e.g. a feature with no test]
- **Integration Risk**: [Low / Medium / High] — [explanation, e.g. a change that touches another feature's Dependencies]

### Recommendations
1. **Cut**: [items to remove to stay on schedule]
2. **Defer**: [items to move to a `later` row in the GDD index]
3. **Keep**: [additions that are necessary]
4. **Flag**: [items that need the project owner's decision]
```

---

## Phase 4: Verdict

Assign a verdict from the net scope change:

| Net Change | Verdict | Meaning |
|-----------|---------|---------|
| ≤10% | **PASS** | On track — within acceptable variance |
| >10–25% | **CONCERNS** | Minor creep — manageable with targeted cuts |
| >25–50% | **FAIL** | Significant creep — cut, or formally extend the plan |
| >50% | **FAIL** | Out of control — stop, re-plan the milestone |

**Before applying that table, check that the percentage means something.** Give **NOT ASSESSED** instead of a percentage when any of these hold:

- The **baseline exists but lists no scope items** (only headings, placeholders, or empty tables). Zero items gives a 0% change that reads as PASS, but nothing was compared.
- The **current state cannot be determined**: no related files, no commits in the window, nothing to read. An unreadable present is not a 0% change, and not −100% either.
- The **denominator is zero** for any other reason. A percentage from no baseline items is not a number.

NOT ASSESSED outranks PASS: a comparison that never happened has not shown the scope is on track. It ranks below CONCERNS and FAIL: measured creep is more actionable than an unmeasurable baseline.

Output the verdict prominently:

```
**Scope Verdict: [PASS / CONCERNS / NOT ASSESSED / FAIL]**
Net change: [+X%] — [On track / Minor creep / Significant creep / Out of control]
           [or: NOT ASSESSED — which side could not be read, and why]
```

---

## Phase 5: Next Steps

After the report, offer a concrete follow-up:

- **PASS**: no action. Re-run before the next milestone.
- **NOT ASSESSED**: say which side was unreadable and what would fix it: write the missing baseline in the design doc or GDD milestone, or point the skill at where the work lives. Do not offer a re-run on the same inputs. It will return the same non-answer.
- **CONCERNS**: offer to find the 2–3 additions with the best cut ratio. Re-scope by editing the GDD Milestones line and the feature's Scope column.
- **FAIL**: recommend the project owner decides. Re-scope in `docs/GDD.md` (Milestones and Scope column), and re-check the estimate against the milestone's test list.

End every verdict except NOT ASSESSED with:
> "Run `/scope-check [name]` again after cuts are made to verify the verdict improves."

---

### Rules

- Scope creep is additions without matching cuts or timeline changes.
- Not every addition is bad. Some are discovered requirements. They must be recorded, with a Decisions row in `docs/GDD.md` if they change a design.
- When recommending cuts, protect the core player experience over nice-to-haves. The GDD Pillars decide what is core.
- Always quantify. "It feels bigger" is not actionable. "+35% items" is.
