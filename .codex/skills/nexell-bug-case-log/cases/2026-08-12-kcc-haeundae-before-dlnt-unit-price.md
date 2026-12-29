# KCC 해운대 우동 오피스텔 before_dlnt 단가 오염

- Case ID: 2026-08-12-kcc-haeundae-before-dlnt-unit-price
- Recorded At: 2026-08-12
- Status: confirmed
- Classification: pre-existing-data, code-defect, operation-process
- Severity: high
- Project/Scope: KCC 해운대 우동 오피스텔, `cntrct_sn=1940`, `prjct_sn=673`, `prjct_ty_code=NR`
- Related Entities: `equipment.eq_sn=16343`, `expect_equipment.equip_sn=4055`, `approval.approval_sn=10264`, `account.DELNG_SN IN (58263, 58264)`
- First Observed: Report "삼성장비매입금액" section showed abnormal outgoing quantity for `AJ072MB1PBC1`.
- Last Verified: 2026-08-12

## Symptom

`project_report_NR.html` displays an abnormal outgoing quantity for model `AJ072MB1PBC1`. The report's contract equipment summary uses `equipment.before_dlnt`, and the model total became `308,387` instead of the expected `122`.

## Confirmed Facts

- Exact project lookup resolved to `cntrct_sn=1940`, `prjct_sn=673`, `prjct_ty_code=NR`.
- `expect_equipment.equip_sn=4055` has contract quantity `cnt_dlnt=125`, model `AJ072MB1PBC1`, unit amount `dlamt=335800`.
- `equipment.eq_sn=15092` contributes `before_dlnt=2`.
- `equipment.eq_sn=16343` has `dlnt=120`, `before_dlnt=308385`, `dlivy_de=2025-09-05`.
- Actual account rows for the same model total to `122` outgoing units:
  - `account.DELNG_SN=55390`, sales row, `DLNT=2`, `DLIVY_DE=2025-06-17`.
  - `account.DELNG_SN=58264`, sales row, `DLNT=120`, `DLIVY_DE=2025-09-05`.
- `308385` is not a quantity in the approval data. It matches the linked purchase row unit amount:
  - `account.DELNG_SN=58263`, purchase row, `DLNT=120`, `DLAMT=308385`.
- Searching `approval.approval_data` for `308385` returned no rows.
- Searching this project's approval JSON for `before_dlnt` returned no rows.

## Evidence

Key DB checks:

```sql
SELECT eq_sn, cntrct_sn, model_no, dlnt, before_dlnt, pamt, samt, dlivy_de, cnnc_sn, reg_dtm
FROM equipment
WHERE eq_sn = 16343;
```

Observed row:

```text
eq_sn=16343, cntrct_sn=1940, model_no=AJ072MB1PBC1,
dlnt=120, before_dlnt=308385, pamt=335800,
samt=41975000, dlivy_de=2025-09-05, cnnc_sn=4055
```

```sql
SELECT s.DELNG_SN AS s_sn, p.DELNG_SN AS p_sn, s.MODEL_NO, s.DLIVY_DE,
       s.DLNT AS s_dlnt, p.DLNT AS p_dlnt, p.DLAMT AS p_dlamt, s.DLAMT AS s_dlamt
FROM account s
JOIN account p
  ON s.CTMMNY_SN=p.CTMMNY_SN
 AND s.CNTRCT_SN=p.CNTRCT_SN
 AND s.PRJCT_SN=p.PRJCT_SN
 AND s.CNNC_SN=p.DELNG_SN
WHERE s.CTMMNY_SN=1
  AND s.CNTRCT_SN=1940
  AND s.PRJCT_SN=673
  AND s.DELNG_SE_CODE='S'
  AND p.DELNG_SE_CODE='P'
  AND s.MODEL_NO='AJ072MB1PBC1';
```

Observed relevant rows:

```text
55390/55389: DLIVY_DE=2025-06-17, s_dlnt=2, p_dlnt=2, p_dlamt=335797, s_dlamt=335800
58264/58263: DLIVY_DE=2025-09-05, s_dlnt=120, p_dlnt=120, p_dlamt=308385, s_dlamt=335800
```

Relevant code references:

- Report API: `src/app/controllers/api/project.py`, `/api/project/ajax_get_reportNR`.
- Report summary query: `src/app/controllers/api/services/project_service.py`, `get_expect_equip_list`, sums `equipment.before_dlnt`.
- Report template: `src/app/templates/project_report_NR.html`, contract equipment table displays `pValue.before_dlnt`.
- Approval completion: `src/app/controllers/api/approval.py`, `/api/approval/update_approval` returns `isEnd=True`.
- Completion caller: `src/app/templates/approval_report.html`, posts approval JSON to `approval.api_url`.
- Samsung equipment completion API: `src/app/controllers/api/sales.py`, `/api/sales/insert_equipment_samsung`.
- Current vulnerable follow-up path: `src/app/controllers/api/sales.py`, `/api/sales/equip_to_account`, trusts request `before_dlnt` as outgoing quantity and updates `equipment.before_dlnt` without a range check.

## Root Cause

Confirmed data root cause: `equipment.eq_sn=16343.before_dlnt` contains purchase unit amount `308385` instead of outgoing quantity `120`.

Confirmed code/process risk: current `/api/sales/equip_to_account` accepts a `before_dlnt` request parameter as the outgoing quantity and updates `equipment.before_dlnt` without validating that it is a non-negative integer no greater than remaining quantity.

Inference: the bad value was likely introduced during follow-up outgoing/account processing or by a manual/older-code data operation. The approval payload for `approval_sn=10264` was normal (`dlnt[]=120`, `dlamt[]=335800`) and did not contain `308385`. The DB has no request/audit log proving the exact actor or parameter payload.

## Fix Or Mitigation

Data correction for this case:

```sql
UPDATE equipment
SET before_dlnt = 120
WHERE eq_sn = 16343
  AND cntrct_sn = 1940
  AND model_no = 'AJ072MB1PBC1'
  AND dlnt = 120
  AND before_dlnt = 308385;
```

Verification query:

```sql
SELECT eq_sn, cntrct_sn, model_no, dlnt, before_dlnt, dlivy_de
FROM equipment
WHERE eq_sn = 16343;
```

Expected report quantity after correction:

```text
AJ072MB1PBC1 total outgoing quantity = 2 + 120 = 122
```

## Verification

Before applying the correction, the report summary query returned:

```text
cnt_dlnt=125, sdlnt=122, before_dlnt=308387
```

After correction, re-run the report API or equivalent query and confirm:

```text
before_dlnt=122
remaining quantity=3
```

## Regression/Prevention Notes

- Rename or separate request parameter meaning in `/api/sales/equip_to_account`; `before_dlnt` currently means both stored cumulative outgoing quantity and requested outgoing quantity.
- Add server validation:
  - requested outgoing quantity must be integer.
  - requested outgoing quantity must be `>= 0`.
  - `equipment.before_dlnt + requested_quantity <= equipment.dlnt`.
- Consider logging approval-completion follow-up writes and manual data corrections with entity IDs and request payloads.
- Add a data health query for active equipment rows where `before_dlnt > dlnt` and especially where `before_dlnt` equals a related `account.DLAMT`.

## Open Questions

- Was `account.DLNT` corrected after an original bad request, leaving only `equipment.before_dlnt` dirty?
- Was this created by older deployed code not present in the current repository?
- Should historical rows with `dlnt < 0` be excluded from generic `before_dlnt > dlnt` anomaly reports as legitimate change/return records?
