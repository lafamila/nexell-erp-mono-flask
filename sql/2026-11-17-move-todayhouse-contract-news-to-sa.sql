-- 오늘의집 업무일지 수주계약소식 SA 월 계약 이관
-- 원본 레거시 계약: 13053 (공조2팀)
-- 2026-09: 13589, 2026-10: 13588, 2026-11: 13587

START TRANSACTION;

SELECT DATE_FORMAT(cntrct_de, '%Y-%m') AS target_month,
       cntrct_sn,
       COUNT(*) AS row_count,
       SUM(cntrct_amount) AS total_amount
  FROM contract_table
 WHERE cntrct_sn=13053
   AND cntrct_de >= '2026-09-01'
   AND cntrct_de < '2026-12-01'
 GROUP BY target_month, cntrct_sn
 ORDER BY target_month;

UPDATE contract_table
   SET cntrct_sn = CASE DATE_FORMAT(cntrct_de, '%Y-%m')
       WHEN '2026-09' THEN 13589
       WHEN '2026-10' THEN 13588
       WHEN '2026-11' THEN 13587
       ELSE cntrct_sn
   END
 WHERE cntrct_sn=13053
   AND cntrct_de >= '2026-09-01'
   AND cntrct_de < '2026-12-01'
   AND EXISTS (
       SELECT 1
         FROM contract target
         JOIN member manager ON manager.mber_sn=target.bsn_chrg_sn
        WHERE target.cntrct_sn = CASE DATE_FORMAT(contract_table.cntrct_de, '%Y-%m')
              WHEN '2026-09' THEN 13589
              WHEN '2026-10' THEN 13588
              WHEN '2026-11' THEN 13587
              ELSE -1
          END
          AND manager.dept_code='SA'
   );

SELECT ROW_COUNT() AS updated_contract_table_rows;

SELECT DATE_FORMAT(ct.cntrct_de, '%Y-%m') AS target_month,
       ct.cntrct_sn,
       c.cntrct_nm,
       m.dept_code,
       COUNT(*) AS row_count,
       SUM(ct.cntrct_amount) AS total_amount
  FROM contract_table ct
  JOIN contract c ON c.cntrct_sn=ct.cntrct_sn
  LEFT JOIN member m ON m.mber_sn=c.bsn_chrg_sn
 WHERE ct.cntrct_sn IN (13589, 13588, 13587)
   AND ct.cntrct_de >= '2026-09-01'
   AND ct.cntrct_de < '2026-12-01'
 GROUP BY target_month, ct.cntrct_sn, c.cntrct_nm, m.dept_code
 ORDER BY target_month;

COMMIT;
