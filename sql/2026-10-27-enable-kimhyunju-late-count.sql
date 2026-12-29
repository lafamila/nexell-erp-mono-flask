-- 김현주 부장 재입사 이후 지각 집계 활성화
-- 코드에서 member.enter_de 이후 기록만 집계하도록 변경한 뒤 적용한다.

START TRANSACTION;

SELECT mber_sn,
       mber_id,
       mber_nm,
       enter_de,
       check_work,
       check_rate,
       mber_sttus_code
  FROM member
 WHERE mber_sn=15;

UPDATE member
   SET check_rate='1',
       update_dtm=NOW(),
       updater_id='nexell'
 WHERE mber_sn=15
   AND mber_id='pm_hjk89'
   AND mber_nm='김현주'
   AND enter_de='2026-09-01'
   AND check_work='1'
   AND mber_sttus_code='H'
   AND check_rate='0';

SELECT ROW_COUNT() AS updated_member_rows;

SELECT mber_sn,
       mber_id,
       mber_nm,
       enter_de,
       check_work,
       check_rate,
       mber_sttus_code
  FROM member
 WHERE mber_sn=15;

COMMIT;
