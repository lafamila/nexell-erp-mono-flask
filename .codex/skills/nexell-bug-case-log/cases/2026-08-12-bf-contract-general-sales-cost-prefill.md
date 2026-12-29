# BF 수주계약 품의에 일반판매 장비가 선입력되는 문제

- Case ID: 2026-08-12-bf-contract-general-sales-cost-prefill
- Recorded At: 2026-08-12
- Status: fixed
- Classification: code-defect
- Severity: high
- Project/Scope: 대우 라디우스 파크, BF 신규 수주계약 품의 화면
- Related Entities: `cntrct_sn=12620`, `prjct_sn=10868`, `prjct_ty_code='BF'`, `progrs_sttus_code='B'`, `approval_sn=6766`, `approval_ty_code=48`, `/api/project/get_cost_bf_bd`, `BF_contract.html`, `BF_update.html`
- First Observed: 2026-08-12
- Last Verified: 2026-08-12

## Symptom

대우 라디우스 파크의 신규 BF 수주계약 품의를 작성하면 사용자가 입력하지 않은 기존 장비 25개가 계약내용에 미리 표시됐다. 이 장비들은 수주계약 품의가 아니라 완료된 일반판매 품의가 생성한 비용 행이었으며, 화면에서 기존 계약내용처럼 주입되어 수주계약 품의를 정상적으로 진행하기 어려웠다.

## Confirmed Facts

- 대상 계약은 `cntrct_sn=12620`, 프로젝트는 `prjct_sn=10868`, 유형은 `BF`, 계약 진행상태는 `B`이다.
- `approval_sn=6766`은 `approval_ty_code=48`인 일반판매 품의이며 제목은 `(빌트인) 재고판매 - 아데스 / 라디우스파크 일반가전 납품건`이다.
- 품의 유형 코드 `48`의 명칭은 `판매(일반,재고,유무상)`이고 완료 API는 `/api/sales/insert_general_sales_BD`이다.
- 품의 `6766`의 완료 시각은 `2024-11-05 15:47:23`이다.
- 대상 프로젝트에는 같은 시각부터 등록된 `C` 비용 행이 25개 있으며 조건은 `cntrct_execut_code='C'`, `ct_se_code='1'`, `purchsofc_sn='2'`이다.
- `/api/project/get_cost_bf_bd`는 해당 계약·프로젝트의 누적 `C` 비용을 `cCostList`로 반환한다.
- 수정 전 BF 신규 수주계약 품의 화면은 `cCostList` 개수만큼 계약내용 행을 만든 뒤 모델, 수량, 매입단가, 계약단가, 수수료율을 각 행에 주입했다.
- 사전입찰 장비는 별도 목록인 `cCostListExtra`로 반환되며, 대상 프로젝트에는 `B` 비용 5개가 있다.
- BF 수주계약 변경품의 화면인 `BF_update.html`은 기존 `cCostList`와 `cCostListByExtra`를 계속 불러와 누적 계약내용을 기준으로 변경 내역을 작성한다.

## Evidence

DB 핵심 조회 결과:

```text
contract/project:
  cntrct_sn=12620, cntrct_nm='대우 라디우스 파크'
  progrs_sttus_code='B', prjct_sn=10868, prjct_ty_code='BF'

general sales approval:
  approval_sn=6766, approval_ty_code=48
  reg_dtm=2024-11-05 15:07:19
  completed_at=2024-11-05 15:47:23

cost aggregates:
  B / ct_se_code=9 / purchsofc_sn=2: 5 rows, regist_dtm=2024-03-28 14:29:13
  C / ct_se_code=1 / purchsofc_sn=2: 25 rows,
      regist_dtm=2024-11-05 15:47:23~2024-11-05 15:47:24
```

사용한 식별 조건:

```sql
SELECT cntrct_sn, prjct_sn, cntrct_execut_code, ct_se_code,
       purchsofc_sn, COUNT(*), MIN(regist_dtm), MAX(regist_dtm)
FROM cost
WHERE cntrct_sn = 12620
  AND prjct_sn = 10868
GROUP BY cntrct_sn, prjct_sn, cntrct_execut_code,
         ct_se_code, purchsofc_sn;
```

관련 코드:

- [`/api/project/get_cost_bf_bd`](../../../../src/app/controllers/api/project.py): 계약·프로젝트 누적 비용 조회 API
- [`get_c_cost_list`](../../../../src/app/controllers/api/services/project_service.py): `C` 비용 조회 서비스
- [`insert_general_sales_BD`](../../../../src/app/controllers/api/services/sales_service.py): 일반판매 완료 데이터 반영
- [`BF_contract.html`](../../../../src/app/templates/approvals/BF_contract.html): BF 신규 수주계약 품의
- [`BF_update.html`](../../../../src/app/templates/approvals/BF_update.html): BF 수주계약 변경품의

## Root Cause

직접 원인은 BF 신규 수주계약 품의 화면이 조회 API의 `cCostList`를 신규 품의의 기본 장비 목록으로 해석한 것이다. `cCostList`는 수주계약 품의에서만 생성된 데이터가 아니라 같은 계약·프로젝트에 누적된 일반판매 비용까지 포함할 수 있다. 그런데 `BF_contract.html`이 이 목록 전체를 계약내용 행으로 복제·주입하면서 일반판매 품의의 25개 장비가 신규 수주계약 품의에 이미 등록된 장비처럼 표시됐다.

처음에는 일반판매 비용 행을 삭제하거나 API에서 특정 비용만 제외하는 방안을 검토했다. 그러나 일반판매 품의가 생성한 비용은 실제 매출 데이터이므로 삭제하면 기존 매출 집계가 달라지고 대시보드 데이터 오류로 이어질 수 있다. 또한 비용의 생성 경로를 휴리스틱 조건으로 구분해 API에서 제외하면 같은 API를 사용하는 품의 조회·변경 흐름의 누적 데이터까지 훼손할 위험이 있다.

업무 흐름상 최초 BF 수주계약 품의에는 기존 누적 장비를 보여줄 필요가 없다. 기존 계약내용을 조회하고 수량을 추가·상계하는 기능은 별도의 BF 수주계약 변경품의에서 담당한다. 따라서 문제의 경계는 저장 데이터나 공용 조회 API가 아니라 신규 수주계약 품의의 화면 초기화 로직이다.

## Fix Or Mitigation

최종 해결은 API와 기존 매출 데이터를 변경하지 않고 BF 신규 수주계약 품의 화면만 수정하는 것이다.

- [`BF_contract.html`](../../../../src/app/templates/approvals/BF_contract.html)의 신규 작성 분기에서 다음 로직을 제거했다.
  - `cCostList` 길이만큼 `construct_tr` 행을 생성하는 호출
  - `cCostList`를 반복하며 모델·수량·금액·수수료율을 계약내용에 주입하는 반복문
  - 주입 후 계약내용 합계를 다시 계산하던 `change` 이벤트 호출
- 신규 품의의 기본 빈 장비 행은 유지했다.
- 사전입찰 장비인 `cCostListExtra` 표시 로직은 유지했다.
- 기존 누적 장비를 사용해야 하는 [`BF_update.html`](../../../../src/app/templates/approvals/BF_update.html)의 변경품의 로직은 수정하지 않았다.
- `/api/project/get_cost_bf_bd` 및 DB의 일반판매 비용 행은 이 해결을 위해 변경하거나 삭제하지 않는다.

## Verification

코드 수준 검증 결과:

```text
- BF_contract.html 신규 작성 렌더링 성공
- BF_contract.html 기존 품의 조회 렌더링 성공
- 신규 작성 결과에서 cCostList 기반 construct_tr 생성·주입 로직이 없음을 확인
- cCostListExtra 기반 사전입찰 장비 표시 로직이 유지됨을 확인
- git diff --check 통과
```

회귀 확인 항목:

1. 대우 라디우스 파크에서 BF 신규 수주계약 품의를 열 때 일반판매 장비 25개가 계약내용에 표시되지 않아야 한다.
2. 신규 계약내용에는 사용자가 작성할 기본 빈 행만 있어야 한다.
3. 사전입찰 장비 5개는 기존과 동일하게 표시되어야 한다.
4. BF 수주계약 변경품의에서는 기존 누적 장비를 조회하고 수량을 추가하거나 음수로 상계할 수 있어야 한다.
5. 일반판매 매출 데이터 및 대시보드 집계는 변경 전과 동일해야 한다.

## Regression/Prevention Notes

- 공용 비용 API의 목록을 화면 목적에 맞는 데이터라고 가정하지 않는다. 신규 작성, 기존 품의 조회, 변경품의는 같은 데이터라도 표시 의미가 다르다.
- 일반판매·옵션·수주계약 등이 함께 사용하는 `cntrct_execut_code='C'`만으로 비용의 생성 업무를 판별해 삭제하거나 필터링하지 않는다.
- 정상 매출 데이터를 화면 문제 해결 목적으로 삭제하면 안 된다. 특히 대시보드와 보고서가 참조하는 비용·매출 행은 보존한다.
- BF 신규 수주계약과 BF 변경품의의 회귀 검증을 분리한다. 신규 품의는 빈 계약내용으로 시작하고, 변경품의만 누적 계약내용을 불러오는 것이 기대 동작이다.
- `cCostList`는 현재 `BF_contract.html`에서 계약 관련 일자(`E_dtm`) 산정에는 계속 사용되지만 장비 행에는 주입되지 않는다.

## Open Questions

- 동일한 화면 초기화 패턴을 가진 BD 신규 수주계약 품의에도 같은 업무 규칙을 적용할지는 별도 확인이 필요하다. 이번 수정 범위는 BF에 한정했다.
- 향후 공용 API의 누적 비용 목록에 생성 업무를 명시하는 source/type 필드를 추가할지는 별도 설계 과제로 남긴다.
