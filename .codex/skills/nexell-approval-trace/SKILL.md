---
name: nexell-approval-trace
description: Trace Nexell ERP approval flows from an approval name or Korean business term. Use when asked to find a 품의서 양식, approval template, DB code mapping, approval lookup API, approval progress/completion API, or final business API executed after approval completion in the nexell_renewal repository.
---

# Nexell Approval Trace

Use this skill in `nexell_renewal` to answer: given a 품의 name such as `옵션행사비`, `수주계약`, or `수주계약 변경`, which DB code rows define it, which template renders the form, which API loads form data, which API updates approval progress, and which final API runs after all approvals complete.

## Workflow

1. Confirm repo root and DB connection.
   - Work from the repo root.
   - Read `src/.env` for `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, and `DB_SCHEME`.
   - Local MySQL is commonly `localhost:33306`, user `root`, schema `nexell_erp_new`. Verify before using it.

2. Find approval type mapping in DB.
   - Search `code` where `parnts_code='APPROVAL_TY_CODE'`.
   - Match on `code_nm`, `code_dc`, `estn_code_b`, and `estn_code_c`.
   - Interpret fields:
     - `code`: `approval.approval_ty_code`
     - `estn_code_a`: parent approval category under `APPROVAL_TTY_CODE`
     - `estn_code_b`: approval template basename under `src/app/templates/approvals/`
     - `estn_code_c`: final business API called after approval completion
     - `code_ordr`: business/order variant, often NR/BD/BF/RD ordering

   Example query:

   ```bash
   mysql -h 127.0.0.1 -P 33306 -uroot '-pPASSWORD' SCHEMA -e "
   SELECT code, code_nm, code_dc, estn_code_a AS parent_code,
          estn_code_b AS template_url, estn_code_c AS api_url, code_ordr
   FROM code
   WHERE parnts_code='APPROVAL_TY_CODE'
     AND (
       code_nm LIKE '%검색어%' OR code_dc LIKE '%검색어%'
       OR estn_code_b LIKE '%검색어%' OR estn_code_c LIKE '%검색어%'
     )
   ORDER BY code_ordr, code;"
   ```

3. Confirm parent category.

   ```sql
   SELECT code, code_nm, code_dc, code_ordr
   FROM code
   WHERE parnts_code='APPROVAL_TTY_CODE'
     AND code IN (...parent_code values...);
   ```

4. Locate templates and client-side lookup APIs.
   - Template path is usually `src/app/templates/approvals/{estn_code_b}.html`.
   - Use `rg` inside the template for `$.ajax`, `/api/`, `get_`, `cntrct_sn`, `prjct_sn`, `approval_sn`, and business-specific keys.
   - For BD/BF built-in cost flows, common lookup endpoint is `/api/project/get_cost_bf_bd`.
   - For approval detail rendering, inspect `src/app/templates/approval_report.html`.

5. Trace approval creation, detail, progress, and completion.
   - In `src/app/controllers/api/services/approval_service.py`:
     - `get_approval_type`: reads `estn_code_b AS template_url` and `estn_code_c AS api_url`
     - `get_approval`: attaches `template_url`, `api_url`, and JSON `approval_data`
     - `insert_approval`: stores `approval.approval_data` as JSON
   - Progress API is usually `src/app/controllers/api/approval.py` route `/update_approval`.
   - Completion behavior: when all `approval_member` rows with `reg_type IN (0,1)` are not `0` or `-1`, `/update_approval` returns `isEnd=True` plus `approval.api_url` and parsed `approval.approval_data`.
   - `approval_report.html` POSTs `approval.approval_data` as JSON to `approval.api_url`.

6. Trace the final business API.
   - Open the route from `code.estn_code_c`, usually in `src/app/controllers/api/project.py`.
   - Follow service calls into `src/app/controllers/api/services/project_service.py`.
   - Identify final DB writes: table names, key filters, inserted/updated columns, and cleanup/delete calls.
   - For contracts or costs, inspect `contract`, `project`, `cost`, `contract_table`, `dspy_option`, `expect_equipment`, and related `code` rows.

7. Check real DB examples.
   - Query recent `approval` rows for the mapped `approval_ty_code`.
   - Extract JSON keys from `approval.approval_data` to identify linked entities.
   - Join `approval_member` to distinguish completed, in-progress, and rejected approvals.

## Output Format

Report in Korean unless the user asks otherwise.

Include:

- DB mapping table: `code`, `code_nm`, parent category, template, final API
- Template files and important line references
- Lookup APIs called by the template
- Approval progress/completion path
- Final business API route and service functions
- DB tables and columns written by the final API
- Recent DB examples when useful
- Any risk or bug suspicion, explicitly labeled as confirmed or inferred

Use clickable local file links with line numbers when referencing code.

## Guardrails

- Do not edit code when the user asks only to find, trace, or summarize.
- Prefer `rg` and direct DB queries over guessing.
- Do not assume DB credentials; read `.env`.
- Treat `code.estn_code_b` and `code.estn_code_c` as the source of truth for template and completion API.
- Distinguish approval storage (`approval`, `approval_member`) from business writes (`cost`, `contract`, etc.).
- Be careful with similarly named rows: `APPROVAL_TY_CODE` is the concrete approval type; `APPROVAL_TTY_CODE` is the parent category.
