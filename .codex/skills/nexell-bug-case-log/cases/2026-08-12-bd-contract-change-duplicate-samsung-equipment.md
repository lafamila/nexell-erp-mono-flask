# BD 수주계약 변경 후 삼성장비 품의에 변경 전 품목이 중복 노출되는 케이스

- Case ID: 2026-08-12-bd-contract-change-duplicate-samsung-equipment
- Recorded At: 2026-08-12
- Status: confirmed
- Classification: code-defect
- Severity: medium
- Project/Scope: BD 수주계약 변경 품의 완료 API, 삼성장비 작성 API
- Related Entities: `contract.cntrct_sn=13496`, `project.prjct_sn=11182`, `approval.approval_sn IN (14129, 14942)`, `expect_equipment.equip_sn IN (5739, 5740, 5741, 5742, 5743, 5744, 5893, 5894, 5895, 5896, 5897)`
- First Observed: 2026-08-12
- Last Verified: 2026-08-12
- Code Fix Status: prevention fix A applied in working tree; retrospective DB correction not applied yet

## Symptom

`대우 평택센터파인(직)` 현장에서 수주계약 변경 품의 완료 후 삼성장비 품의서를 작성하면 변경 전 수주계약 품목과 변경 후 품목이 함께 표시된다. 사용자는 변경 후 기준 장비만 기대하지만, 화면에는 기존 품목 6개와 변경 후 신규 품목 5개가 동시에 보인다.

## Confirmed Facts

- 대상 현장:
  - `contract.cntrct_sn=13496`
  - `project.prjct_sn=11182`
  - `contract.cntrct_no=2605-빌-018`
  - `contract.spt_nm=대우 평택센터파인(직)`
  - `contract.prjct_ty_code=BD`
- 관련 품의:
  - `approval_sn=14129`, `approval_ty_code=44`, `BD_contract`, 수주계약, 완료 시각 `2026-05-29 07:26:14`
  - `approval_sn=14942`, `approval_ty_code=45`, `BD_update`, 수주계약 변경, 완료 시각 `2026-07-29 09:21:56`
- 수주계약 변경 품의 `14942`의 `approval_data.model_no[]/qy[]`에는 기존 품목을 음수로 제거하고 변경 품목을 양수로 추가하는 행이 함께 저장되어 있다.
- `cost` 테이블에는 변경 품의 완료 후 `extra_sn=1`로 기존 품목의 음수행과 변경 품목의 양수행이 모두 들어갔다.
- `expect_equipment`에는 최초 수주계약 품목 6개가 남아 있고, 변경 품의의 양수행 5개만 추가되어 있다. 변경 품의의 음수행은 `expect_equipment`에 반영되지 않았다.
- `BD_samsung` 작성 화면은 `/api/project/get_cost_bf_bd`의 `samsungList`를 그대로 장비 행으로 표시한다.
- `/api/project/get_cost_bf_bd`는 `prj.get_expect_equip_list(params)`를 호출하고, 이 조회는 `expect_equipment`의 양수 합계 행을 기준으로 삼성장비 목록을 만든다.
- 전체 DB 기준으로 `approval_ty_code=45` BD 수주계약 변경 품의 33건 중 `approval_data.qy[]`에 음수 수량이 있는 품의는 28건이다.
- 음수 품목 127행 중 현재 `expect_equipment`에 동일 계약/모델/매입단가의 양수 기대장비가 남아 있는 행은 85행이며, 영향을 받는 품의는 23건이다.

## Evidence

`approval_sn=14942` 품목 배열 요약:

```text
변경 전 제거:
NQ36A6555CK            -157
NQ50T8539BK             -56
DW80H71Y1B0            -113
DW80F75K1UAP/S(W6)      -11
DW80F75K1UAP/S(39)      -48
비스포크1도어세트       -188

변경 후 추가:
NQ36A6555CK             157
NQ50T8539BK              56
DW80H71Y1B0             113
DW80F75K1UAP(새틴)       59
비스포크1도어세트(새틴) 188
```

`expect_equipment` 실제 표시 대상:

```text
최초 수주계약 생성분:
5739 NQ36A6555CK              157
5740 NQ50T8539BK               56
5741 DW80H71Y1B0              113
5742 DW80F75K1UAP/S(W6)        11
5743 DW80F75K1UAP/S(39)        48
5744 비스포크1도어세트        188

수주계약 변경 생성분:
5893 NQ36A6555CK              157
5894 NQ50T8539BK               56
5895 DW80H71Y1B0              113
5896 DW80F75K1UAP(새틴)        59
5897 비스포크1도어세트(새틴)  188
```

Code references:

- `src/app/controllers/api/project.py:update_BD_c_project`
  - completion route calls `insert_bd_expect_equipment(params)` before `update_BF_c_project(params)`.
- `src/app/controllers/api/services/project_service.py:insert_bd_expect_equipment`
  - loops through `model_no[]`, `qy[]`, and related arrays.
  - skips rows where `qy <= 0`.
  - inserts only positive rows into `expect_equipment`.
- `src/app/controllers/api/project.py:get_cost_bf_bd`
  - returns `result["samsungList"] = prj.get_expect_equip_list(params)`.
- `src/app/templates/approvals/BD_samsung.html`
  - renders every row in `pResult.samsungList`.

## Root Cause

BD 수주계약 변경 완료 API가 변경 품의의 음수 품목을 `expect_equipment`에 반영하지 않는다. `cost`에는 변경 전 품목을 빼는 음수행이 들어가지만, 삼성장비 작성 화면의 원천인 `expect_equipment`에는 음수행이 없어서 기존 수주계약 품목이 제거되지 않는다. 그 결과 기존 품목과 변경 후 품목이 동시에 노출된다.

## Affected Scope

2026-08-12 DB 점검 기준:

```text
BD 수주계약 변경 품의 전체: 33건
음수 qy[] 포함 품의: 28건
음수 품목 행: 127행
현재 expect_equipment 양수 잔존 확인 품의: 23건
현재 expect_equipment 양수 잔존 품목 행: 85행
```

따라서 음수 `qy[]`가 있는 28건은 모두 동일 코드 경로의 위험군이다. 실제 삼성장비 작성 화면에서 중복 표시가 확인될 가능성이 높은 건 현재 `expect_equipment` 양수 잔존이 확인된 23건이다.

## Fix Or Mitigation

권장 수정 방향:

- `update_BD_c_project` 경로에서 `insert_bd_expect_equipment`가 BD 수주계약 변경의 `qy < 0` 행을 기존 `expect_equipment`를 상계하는 음수행으로 반영하도록 수정한다.
- 또는 BD 삼성장비 조회용 API에서 `cost`의 최신 계약 변경 순수량을 기준으로 `samsungList`를 생성하도록 별도 조회를 둔다.

선택한 코드 수정 방향:

- `expect_equipment`를 삭제하거나 기존 수량을 0으로 직접 수정하지 않고, 변경 품의의 음수 수량을 별도 음수 row로 누적 반영한다.
- 이유는 `expect_equipment`가 품의 결과의 누적 상태처럼 사용되고 있어 기존 row를 삭제/변형하면 최초 수주계약 품의 결과와 후속 변경 품의 결과의 이력이 DB 상태에서 사라지기 때문이다.
- 동일 계약/모델/단가/수량이 완전히 일치하는 row를 찾더라도, 해당 `equip_sn`이 삼성장비 품의, 출고, 보고서 계산, 과거 품의 검증의 기준으로 이미 쓰였을 수 있으므로 삭제 또는 0수정은 과거 데이터 의미를 바꿀 위험이 있다.
- 부분 변경(`+10` 이후 `-3`)에서는 삭제/0수정 방식이 업무 의미와 맞지 않는다. 누적 방식은 `+10`, `-3`을 함께 보존하고 조회에서 `SUM(cnt_dlnt)=7`로 계산할 수 있다.

거부한 위험한 대안:

- `qy < 0`인 경우 `cntrct_sn + model_no + dlamt + ABS(qy)`까지 완전히 일치하는 양수 `expect_equipment` row를 찾아 삭제한다.
- 또는 해당 row의 `cnt_dlnt`를 0으로 수정한다.
- 이 방식은 이력 손실, 참조 데이터 훼손, 동일 조건 중복 row 오판, 부분 변경 미지원 위험이 있어 기본 재발방지책으로 부적합하다.

데이터 임시 조치 방향:

- `approval_sn=14942`의 음수 품목 6개에 대응하는 `expect_equipment` 음수행을 생성하거나, 기존 `expect_equipment` 행을 업무 기준에 맞게 무효화/상계한다.
- 출고 이력이 있는 품목이 있다면 출고기록 보존 방식과 상계 방식을 먼저 결정해야 한다.

2026-08-12 진행 현장(`project.progrs_sttus_code='P'`) 소급 후보:

```text
approval_sn=15066, cntrct_sn=13123, 대상 강원홍천 가전납품
- CHP-7211N -1행은 품의에는 있으나 현재 매칭되는 양수 expect_equipment가 없어 A 로직 기준 소급 insert 대상 없음.

approval_sn=14942, cntrct_sn=13496, 대우 평택센터파인(직)
- source_equip_sn=5739, NQ36A6555CK, cnt_dlnt=-157, dlamt=245300, samt=-245300, dlivy_amt=405000
- source_equip_sn=5740, NQ50T8539BK, cnt_dlnt=-56, dlamt=693000, samt=-693000, dlivy_amt=1020000
- source_equip_sn=5741, DW80H71Y1B0, cnt_dlnt=-113, dlamt=537900, samt=-537900, dlivy_amt=1190000
- source_equip_sn=5742, DW80F75K1UAP/S(W6), cnt_dlnt=-11, dlamt=1089000, samt=-1089000, dlivy_amt=1790000
- source_equip_sn=5743, DW80F75K1UAP/S(39), cnt_dlnt=-48, dlamt=1089000, samt=-1089000, dlivy_amt=1790000
- source_equip_sn=5744, 비스포크1도어세트, cnt_dlnt=-188, dlamt=3697100, samt=-3697100, dlivy_amt=6147000

approval_sn=14091, cntrct_sn=13478, 코리아스피드 동두천
- source_equip_sn=5710, NQ36A6555CK, cnt_dlnt=-3, dlamt=295650, samt=-363000, dlivy_amt=405000
```

## Verification

수정 후 검증 기준:

- `cntrct_sn=13496`의 `BD_samsung` 작성 화면에서 변경 전 품목이 중복 표시되지 않아야 한다.
- 변경 후 기준으로 남아야 할 품목은 다음 5개다.

```text
NQ36A6555CK
NQ50T8539BK
DW80H71Y1B0
DW80F75K1UAP(새틴)
비스포크1도어세트(새틴)
```

- 삭제된 기존 품목은 삼성장비 작성 화면에 출고가능 품목으로 남지 않아야 한다.

## Regression/Prevention Notes

- BD 수주계약 변경 품의의 `cost` 반영과 `expect_equipment` 반영이 동일한 변경 의미를 가져야 한다.
- 변경 품의가 `-수량` 행을 저장하는 경우, 삼성장비 기대장비 테이블에도 동일한 상계가 적용되어야 한다.
- 이미 출고된 장비가 포함된 변경 품의는 별도 상계/이관 기준이 필요하다.
- 기존 `expect_equipment` row 삭제/0수정 방식은 과거 품의 결과를 변형하므로, 재발방지 기본 전략으로 사용하지 않는다. 데이터 보정도 가능한 한 음수 상계 row 추가 방식으로 수행한다.

## Open Questions

- BD 수주계약 변경에서 삭제 품목의 `expect_equipment`를 음수행으로 상계할지, 기존 행을 직접 갱신/삭제할지 결정이 필요하다.
- 이미 삼성장비 품의로 출고된 품목을 수주계약 변경에서 삭제하는 경우 출고기록을 유지할지, 이관할지, 취소할지 업무 기준이 필요하다.
