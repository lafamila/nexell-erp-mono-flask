---
name: nexell-bug-case-log
description: Record, classify, and retrieve Nexell project-only bug/error cases for later root-cause analysis. Use when asked to log an error case, summarize known bugs, decide whether a defect was pre-existing or introduced by a fix, compare a new issue with prior incidents, or maintain bug case records with cause, solution, dates, evidence, and operational follow-up in this nexell_renewal repository.
---

# Nexell Bug Case Log

Use this project-only skill to keep durable records of investigated defects and operational data issues. The goal is to make future analysis answerable from evidence: whether a bug was already present, caused by a recent code/data fix, or points to a deeper process/design problem.

## Storage

- Store case files under `.codex/skills/nexell-bug-case-log/cases/`.
- Name files as `YYYY-MM-DD-short-slug.md`.
- Keep one defect or closely related incident family per file.
- Do not store credentials, session cookies, private passwords, or full dumps.
- Use `scripts/list_cases.py` to export case metadata for review or statistics.

## Case Template

Use this structure for each case:

```markdown
# <Short Korean/English Case Title>

- Case ID: YYYY-MM-DD-short-slug
- Recorded At: YYYY-MM-DD
- Status: investigating | confirmed | fixed | mitigated | monitoring
- Classification: pre-existing-data | introduced-by-fix | code-defect | data-entry | operation-process | unknown
- Severity: low | medium | high | critical
- Project/Scope:
- Related Entities:
- First Observed:
- Last Verified:

## Symptom

## Confirmed Facts

## Evidence

## Root Cause

## Fix Or Mitigation

## Verification

## Regression/Prevention Notes

## Open Questions
```

## Workflow

1. Identify scope.
   - Prefer stable IDs over names: `cntrct_sn`, `prjct_sn`, `approval_sn`, `eq_sn`, `delng_sn`, API route, template, and function names.
   - If the issue is DB-backed, query the local DB through `src/.env` settings.

2. Classify carefully.
   - `pre-existing-data`: Bad data existed before current code changes or is not attributable to the current fix.
   - `introduced-by-fix`: Evidence shows a recent fix/change created the defect.
   - `code-defect`: Current code can generate or fail to prevent the defect.
   - `data-entry`: Stored input appears user-entered and inconsistent with valid business ranges.
   - `operation-process`: Workflow or operating practice allows ambiguous/manual corrections without traceability.
   - `unknown`: Evidence is insufficient.

3. Record evidence.
   - Include SQL predicates and key result rows, not full table dumps.
   - Include clickable local code references when code is relevant.
   - Separate confirmed facts from inference.

4. Document fix path.
   - For data fixes, include guarded SQL with identifying predicates and a verification query.
   - For code fixes, include target files/functions and intended regression test or manual check.
   - For operational fixes, state the process/control gap.

5. Before finalizing.
   - Check whether a similar case already exists in `cases/`.
   - Update an existing case if it is the same incident family.
   - Create a new case if the root cause, scope, or entity set differs.

## Retrieval

When comparing a new issue against known cases:

```bash
rg -n "<model|table|column|api|cntrct_sn|symptom keyword>" .codex/skills/nexell-bug-case-log/cases
```

Summarize matches by status, classification, root cause, and whether the new issue is likely pre-existing, introduced, or unresolved root-cause work.

For a structured overview:

```bash
python3 .codex/skills/nexell-bug-case-log/scripts/list_cases.py --format tsv
python3 .codex/skills/nexell-bug-case-log/scripts/list_cases.py --format json
```
