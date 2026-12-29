-- 2026-09-01 운영 백업 기준: pm_hjk89(mber_sn=15) 지각 33건, check_rate=1.
-- 기준일 이후 새로 생긴 출퇴근 기록은 삭제하지 않는다.
START TRANSACTION;

DELETE h
  FROM T_SECOM_WORKHISTORY h
  JOIN member m
    ON CAST(h.Sabun AS CHAR) = CAST(m.mber_sn AS CHAR)
 WHERE m.mber_id = 'pm_hjk89'
   AND m.mber_sn = 15
   AND h.WorkDate <= '20260901'
   AND h.WSTime <> ''
   AND CASE DAYOFWEEK(STR_TO_DATE(h.WorkDate, '%Y%m%d'))
         WHEN 1 THEN 0
         WHEN 7 THEN 0
         WHEN 2 THEN SUBSTRING(h.WSTime, 9, 4) > '0900'
         ELSE SUBSTRING(h.WSTime, 9, 4) > '0840'
       END = 1;

UPDATE member
   SET check_rate = '0'
 WHERE mber_id = 'pm_hjk89'
   AND mber_sn = 15;

COMMIT;

SELECT COUNT(*) AS remaining_late_count
  FROM T_SECOM_WORKHISTORY h
  JOIN member m
    ON CAST(h.Sabun AS CHAR) = CAST(m.mber_sn AS CHAR)
 WHERE m.mber_id = 'pm_hjk89'
   AND m.mber_sn = 15
   AND h.WorkDate <= '20260901'
   AND h.WSTime <> ''
   AND CASE DAYOFWEEK(STR_TO_DATE(h.WorkDate, '%Y%m%d'))
         WHEN 1 THEN 0
         WHEN 7 THEN 0
         WHEN 2 THEN SUBSTRING(h.WSTime, 9, 4) > '0900'
         ELSE SUBSTRING(h.WSTime, 9, 4) > '0840'
       END = 1;

SELECT mber_sn, mber_id, check_rate
  FROM member
 WHERE mber_id = 'pm_hjk89'
   AND mber_sn = 15;
