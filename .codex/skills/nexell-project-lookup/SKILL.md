---
name: nexell-project-lookup
description: Find Nexell contract and project identifiers from a Korean site/project name, contract number, client name, or similar fuzzy expression. Use when Codex needs to query the local DB to extract cntrct_sn, prjct_sn, prjct_ty_code, contract status, or likely matching project candidates in the nexell_renewal repository.
---

# Nexell Project Lookup

Use this skill to turn a human site name such as `대우 흑석11`, `청주 푸르지오`, or a partial contract number into DB identifiers: `cntrct_sn`, `prjct_sn`, and project type.

## Workflow

1. Confirm DB connection.
   - Read `src/.env` for DB settings.
   - Use the local DB directly; do not guess credentials.

2. Normalize the user's expression before querying.
   - Keep the raw search phrase.
   - Also search with whitespace removed.
   - Split into useful tokens by spaces, slashes, hyphens, parentheses, and common suffix noise.
   - Keep distinctive tokens such as contractor, site name, block name, district, and project number.
   - Drop low-signal words only if needed: `수주계약`, `품의`, `옵션`, `현장`, `건`, `의`, `더`, etc.

3. Run broad candidate queries first.
   - Search `contract.cntrct_nm`, `contract.spt_nm`, `contract.cntrct_no`, and client name from `bcnc`.
   - Join `project` by `project.cntrct_sn=contract.cntrct_sn`.
   - Include status, dates, and sales/project type to disambiguate.

   Example broad query:

   ```sql
   SELECT c.cntrct_sn, p.prjct_sn, c.prjct_ty_code,
          c.cntrct_no, c.cntrct_nm, c.spt_nm,
          c.progrs_sttus_code,
          (SELECT code_nm FROM code WHERE parnts_code='PROGRS_STTUS_CODE' AND code=c.progrs_sttus_code) AS progrs_sttus_nm,
          c.cntrct_de, c.expect_de,
          b.bcnc_nm,
          p.prjct_nm
   FROM contract c
   LEFT JOIN project p ON p.cntrct_sn=c.cntrct_sn
   LEFT JOIN bcnc b ON b.bcnc_sn=c.bcnc_sn
   WHERE c.ctmmny_sn=1
     AND (
       c.cntrct_no LIKE '%검색어%'
       OR c.cntrct_nm LIKE '%검색어%'
       OR c.spt_nm LIKE '%검색어%'
       OR p.prjct_nm LIKE '%검색어%'
       OR b.bcnc_nm LIKE '%검색어%'
     )
   ORDER BY c.cntrct_de DESC, c.cntrct_sn DESC
   LIMIT 50;
   ```

4. If broad search is weak, run token intersection.
   - Build a query where every high-signal token appears in at least one searchable field.
   - Use `REPLACE(field, ' ', '')` for no-space matching.
   - If no result, remove one low-confidence token and retry.

   Token pattern:

   ```sql
   AND (
     CONCAT_WS(' ', c.cntrct_no, c.cntrct_nm, c.spt_nm, p.prjct_nm, b.bcnc_nm) LIKE '%토큰1%'
     OR REPLACE(CONCAT_WS('', c.cntrct_no, c.cntrct_nm, c.spt_nm, p.prjct_nm, b.bcnc_nm), ' ', '') LIKE '%토큰1%'
   )
   ```

5. Rank and disambiguate.
   - Prefer exact `cntrct_no` matches first.
   - Then prefer candidates matching more user tokens.
   - Prefer active/relevant statuses for the user's task:
     - `B`: pre-contract/bid-like stage
     - `P`: contract/progress stage
     - `C`: completed stage
   - If multiple plausible candidates remain, report the top candidates and ask only when choosing one would affect the answer.

6. Return identifiers and evidence.
   - Always include `cntrct_sn`, `prjct_sn`, `prjct_ty_code`, `cntrct_no`, `cntrct_nm` or `spt_nm`, and status.
   - Include the exact query strategy used, briefly.
   - If the next task is report tracing, the result can be used with `$nexell-report-part-trace`.
   - If the next task is approval tracing, the result can be used with `$nexell-approval-trace`.

## Output Format

Report in Korean unless asked otherwise.

Use a compact table:

| rank | cntrct_sn | prjct_sn | type | status | cntrct_no | name | why |

Then state the selected candidate if one is clearly best.

## Guardrails

- Do not rely on a single fuzzy match if there are multiple plausible contracts.
- Do not edit code for lookup tasks.
- Do not assume `project.prjct_sn` exists; some contracts may not have a project row yet.
- Prefer DB evidence over filename or UI guesses.
