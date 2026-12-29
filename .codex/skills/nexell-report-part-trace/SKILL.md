---
name: nexell-report-part-trace
description: Trace Nexell project report sections from cntrct_sn, prjct_sn, project type, and a requested report part name. Use when asked to find which report template, report API, service queries, and DB tables feed a specific report section such as 삼성장비금액, 장비매입금, 수주계약내역, 옵션행사비, 외주비, 수금, 세금계산서, or 기성 in nexell_renewal.
---

# Nexell Report Part Trace

Use this skill to explain how a specific project report section is populated. Inputs are ideally `cntrct_sn`, `prjct_sn`, and `prjct_ty_code`; if they are missing, `$nexell-project-lookup` can be used first to find them.

## Workflow

1. Confirm identifiers.
   - Required: `cntrct_sn`, `prjct_sn`, `prjct_ty_code`.
   - If the user provides only a site name, optionally use `$nexell-project-lookup` or follow its workflow.
   - Verify the identifiers in DB before tracing:

   ```sql
   SELECT c.cntrct_sn, p.prjct_sn, c.prjct_ty_code,
          c.cntrct_no, c.cntrct_nm, c.spt_nm, c.progrs_sttus_code
   FROM contract c
   LEFT JOIN project p ON p.cntrct_sn=c.cntrct_sn
   WHERE c.cntrct_sn=...;
   ```

2. Select the report template and API.
   - `NR` and often `RF`: `src/app/templates/project_report_NR.html`, `/api/project/ajax_get_reportNR`
   - `RD`: `src/app/templates/project_report_RD.html`, `/api/project/ajax_get_reportRD`
   - `BD`: `src/app/templates/project_report_BD.html`, `/api/project/ajax_get_reportBD`
   - `BF`: `src/app/templates/project_report_BF.html`, `/api/project/ajax_get_reportBF`
   - Confirm by searching `url: '/api/project/ajax_get_report...` in the selected template.

3. Locate the requested section in the template.
   - Search the template for the user's Korean part name and likely synonyms.
   - For `삼성장비금액`, search also: `삼성장비`, `장비매입`, `equipList`, `samsungList`, `expect_equipment`, `report_s_account`.
   - For option/event cost, search: `옵션행사비`, `D_7`, `E_7`, `dspy_option`.
   - For contract/order sections, search: `수주계약`, `cCostList`, `contract`, `cntrct`.
   - For collection/payment/tax sections, search: `rcppay`, `taxbil`, `수금`, `세금계산서`.

4. Trace from template variable to AJAX result key.
   - Find the AJAX success handler.
   - Identify which `pResult.<key>` populates the section.
   - Capture the DOM target or table body, calculations, filters, and total fields.

5. Trace the report API route.
   - Open `src/app/controllers/api/project.py`.
   - Locate the selected route:
     - `ajax_get_reportNR`
     - `ajax_get_reportRD`
     - `ajax_get_reportBD`
     - `ajax_get_reportBF`
   - Map `result["key"] = prj.service_function(params)` assignments.
   - The route usually enriches `params` with `s_cntrct_sn` and `s_prjct_sn` from request args.

6. Trace service functions and DB tables.
   - Open `src/app/controllers/api/services/project_service.py`.
   - For each result key used by the section, inspect the service function query.
   - Identify source tables, join keys, filters, date/status conditions, grouping, and calculated aliases.

   Common report data keys:

   - `contract`: `get_contract`
   - `project`: `get_project`
   - `bCostList`: pre-contract/bid costs
   - `cCostList`: contract/progress costs
   - `cCostListExtra`, `eCostListExtra`, `gCostListExtra`: BD/BF pre-contract auxiliary cost lists
   - `eCostList`, `gCostList`: execution/general cost lists
   - `equipList`: expected Samsung equipment list
   - `equipOtherList`: expected other equipment list
   - `samsungList`: expected equipment list used by BD/BF report flows
   - `progress`: contract progress records
   - `rcppayList`: receipt/payment records
   - `taxbilList`: tax bill records

7. Verify with DB samples when useful.
   - Run the service query or a simplified equivalent using the provided `cntrct_sn` and `prjct_sn`.
   - Compare row counts and totals with template calculations if the user asks about correctness.

## Output Format

Report in Korean unless asked otherwise.

Include:

- Selected report template and AJAX endpoint
- Section label and line references in the template
- `pResult` keys used by the section
- Route assignments in `project.py`
- Service functions and source DB tables
- Important filters and calculations
- DB sample rows or totals when useful
- Confirmed findings vs inferred behavior

Use clickable local file links with line numbers for code references.

## Guardrails

- Do not edit code for trace-only requests.
- Do not assume the report template solely from the file name; verify by project type and AJAX endpoint.
- If multiple sections share a label, report all candidates and explain which one matches the user's requested part.
- If identifiers are missing or ambiguous, use project lookup first only when it is needed to avoid guessing.
