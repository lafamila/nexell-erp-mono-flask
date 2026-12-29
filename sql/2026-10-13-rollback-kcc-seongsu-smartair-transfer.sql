-- 자재 이관 부분 롤백
-- KCC 평택 사무3동 -> KCC 성수동 삼원 업무시설
-- 대상: 2026-07-30 스마트에어자재(06/30), 타사자재 12,100,000원 1건
--
-- 원본 현장: cntrct_sn=12965, prjct_sn=10996
-- 이관 현장: cntrct_sn=12679, prjct_sn=10904
-- 대상 account: P=74345, S=74346(cnnc_sn=74345)

START TRANSACTION;

-- 실행 전 상태 확인
SELECT delng_sn,
       delng_se_code,
       cntrct_sn,
       prjct_sn,
       delng_ty_code,
       bcnc_sn,
       model_no,
       dlnt,
       dlamt,
       ddt_man,
       dlivy_de,
       cnnc_sn
  FROM account
 WHERE delng_sn IN (74345, 74346)
 ORDER BY delng_sn;

-- 두 행이 모두 이전 이관 결과와 정확히 일치할 때만 함께 원복한다.
UPDATE account
   SET cntrct_sn = 12965,
       prjct_sn = 10996
 WHERE delng_sn IN (74345, 74346)
   AND cntrct_sn = 12679
   AND prjct_sn = 10904
   AND model_no = '스마트에어자재(06/30)'
   AND dlnt = 1
   AND dlamt = 12100000
   AND ddt_man = '2026-07-30'
   AND (
        (delng_sn = 74345
         AND delng_se_code = 'P'
         AND delng_ty_code = 4
         AND bcnc_sn = 355
         AND cnnc_sn IS NULL)
        OR
        (delng_sn = 74346
         AND delng_se_code = 'S'
         AND delng_ty_code = 12
         AND bcnc_sn = 10
         AND dlivy_de = '2026-07-30'
         AND cnnc_sn = 74345)
   )
   AND 2 = (
       SELECT COUNT(*)
         FROM (
             SELECT guard_row.delng_sn
               FROM account guard_row
              WHERE guard_row.delng_sn IN (74345, 74346)
                AND guard_row.cntrct_sn = 12679
                AND guard_row.prjct_sn = 10904
                AND guard_row.model_no = '스마트에어자재(06/30)'
                AND guard_row.dlnt = 1
                AND guard_row.dlamt = 12100000
                AND guard_row.ddt_man = '2026-07-30'
                AND (
                     (guard_row.delng_sn = 74345
                      AND guard_row.delng_se_code = 'P'
                      AND guard_row.delng_ty_code = 4
                      AND guard_row.bcnc_sn = 355
                      AND guard_row.cnnc_sn IS NULL)
                     OR
                     (guard_row.delng_sn = 74346
                      AND guard_row.delng_se_code = 'S'
                      AND guard_row.delng_ty_code = 12
                      AND guard_row.bcnc_sn = 10
                      AND guard_row.dlivy_de = '2026-07-30'
                      AND guard_row.cnnc_sn = 74345)
                )
         ) guard_rows
   );

SELECT ROW_COUNT() AS updated_account_rows;

-- 실행 후 두 행이 성수동 삼원 업무시설로 원복됐는지 확인
SELECT a.delng_sn,
       a.delng_se_code,
       a.cntrct_sn,
       c.cntrct_nm,
       a.prjct_sn,
       a.delng_ty_code,
       a.bcnc_sn,
       a.model_no,
       a.dlnt,
       a.dlamt,
       a.ddt_man,
       a.dlivy_de,
       a.cnnc_sn
  FROM account a
  LEFT JOIN contract c ON c.cntrct_sn=a.cntrct_sn
 WHERE a.delng_sn IN (74345, 74346)
 ORDER BY a.delng_sn;

COMMIT;
