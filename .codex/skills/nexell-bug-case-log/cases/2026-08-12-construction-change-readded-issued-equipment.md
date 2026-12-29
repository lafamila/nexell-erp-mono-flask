# 공사변경 삭제 후 동일 장비 재등록 시 기존 출고수량이 신규 장비에 상계되는 케이스

- Case ID: 2026-08-12-construction-change-readded-issued-equipment
- Recorded At: 2026-08-12
- Status: investigating
- Classification: operation-process
- Severity: medium
- Project/Scope: 삼성장비 품의 작성 API, 공사변경(new) 결재완료 후 `expect_equipment` 출고가능수량 계산
- Related Entities: `contract.cntrct_sn=13166`, `project.prjct_sn=11065`, `approval.approval_sn IN (15041, 15144)`, `expect_equipment.equip_sn IN (5567, 5851, 5900)`, model `AM020BN1PBH1`
- First Observed: 2026-08-12
- Last Verified: 2026-08-12

## Symptom

공사변경 전에 이미 출고된 장비를 공사변경으로 삭제한 뒤, 동일 모델/동일 단가의 장비를 다시 신규 등록하면 삼성장비 품의 작성 화면에서 새로 등록한 장비의 출고가능수량이 0으로 표시된다.

## Confirmed Facts

- `AM020BN1PBH1` 모델은 `expect_equipment.equip_sn=5567`로 `+1` 등록된 뒤 `equipment`에서 `dlnt=1` 출고 처리되었다.
- 이후 공사변경으로 `expect_equipment.equip_sn=5851`이 `-1` 등록되어 해당 모델/단가 장비가 삭제되었다.
- 이후 다시 공사변경 품의 `approval_sn=15041`에서 `expect_equipment.equip_sn=5900`이 `+1` 신규 등록되었다.
- `equip_sn=5900` 자체에는 출고 이력이 없으므로 행 단위로는 출고가능수량이 1이다.
- 삼성장비 작성 API는 `equip_sn` 단위가 아니라 `model_no`, `prdlst_se_code`, `bcnc_sn`, `delng_ty_code`, `dlamt`, `cntrct_sn` 단위로 그룹핑한다.
- 현재 그룹 기준 계산에서는 `5567(+1, 출고 1)`, `5851(-1)`, `5900(+1, 출고 0)`이 하나로 묶여 기대수량 1, 출고수량 1, 출고가능수량 0으로 표시된다.

## Evidence

Key DB rows:

```text
expect_equipment
5567  AM020BN1PBH1  +1  dlamt=275616  출고수량=1
5851  AM020BN1PBH1  -1  dlamt=275616  출고수량=0
5900  AM020BN1PBH1  +1  dlamt=275616  출고수량=0
```

API grouping reference:

- `src/app/controllers/api/services/project_service.py:get_expect_equip_list`
- Group keys: `e.model_no`, `e.prdlst_se_code`, `e.bcnc_sn`, `e.delng_ty_code`, `e.dlamt`, `e.cntrct_sn`

UI limit reference:

- `src/app/templates/approvals/NR_samsung.html`
- 화면은 `cnt_dlnt - sdlnt`를 출고가능수량으로 보고, 입력 출고수량이 이를 초과하면 자동으로 낮춘다.

## Root Cause

기존 출고기록과 공사변경 삭제행의 상계 관계가 DB상 명시되어 있지 않다. 그래서 삭제 후 동일 장비를 다시 신규 등록하면, 과거 출고수량이 새로 등록한 장비까지 이미 출고된 것처럼 그룹 합산에 포함된다.

## Fix Or Mitigation

해결방안은 아직 결정 중이다.

- 선택지 1: 기존 출고기록을 삭제하거나 무효화해서 새롭게 등록한 장비를 다시 출고 가능하게 만든다.
- 선택지 2: 기존 출고기록을 새로 등록된 장비로 옮겨서 출고가 불가능한 상태를 그대로 유지한다.

결정 전까지는 데이터 수정이나 코드 수정 없이 원인 추적 상태로 유지한다.

## Verification

검증 기준:

- 선택지 1을 택하면 `AM020BN1PBH1` 신규행 `equip_sn=5900` 기준 출고가능수량이 1로 표시되어야 한다.
- 선택지 2를 택하면 기존 출고기록이 `equip_sn=5900`에 연결되고 출고가능수량 0이 유지되어야 한다.
- 어느 쪽이든 공사변경 삭제행 `-1`과 실제 출고기록의 업무상 관계가 추적 가능해야 한다.

## Regression/Prevention Notes

- 공사변경으로 이미 출고된 장비를 삭제하거나 동일 장비를 재등록하는 운영 절차를 정의해야 한다.
- `expect_equipment` 감액행이 어떤 기대장비 또는 출고기록을 상계하는지 추적할 수 있는 연결 정보가 없으면 같은 문제가 반복될 수 있다.
- 삼성장비 작성 API에서 `sdlnt`/`before_dlnt`를 그룹 전체 기준으로 합산하는 별도 결함도 점검 대상이다.

## Open Questions

- 이미 출고된 장비가 공사변경으로 삭제될 때 기존 출고기록을 삭제/무효화해야 하는가?
- 아니면 기존 출고기록을 새로 생성된 동일 장비 기대행으로 이관해야 하는가?
- 동일 모델/동일 단가 재등록을 신규 출고 대상으로 볼지, 기존 출고 이력과 연속된 동일 품목으로 볼지 업무 기준이 필요하다.
