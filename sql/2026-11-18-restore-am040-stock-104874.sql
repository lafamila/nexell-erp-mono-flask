-- AM040BXMDBH1 stock_sn=104874 이현창고 복원
-- 2026-11-11 생성된 고아 판매로그만 제거하여 직전 이현창고 로그를 최신 상태로 되돌린다.

START TRANSACTION;

SELECT log_sn, stock_sn, stock_sttus, cntrct_sn, delng_sn, ddt_man, cnnc_sn
  FROM stock_log
 WHERE stock_sn=104874
 ORDER BY log_sn;

DELETE FROM stock_log
 WHERE log_sn=207171
   AND stock_sn=104874
   AND stock_sttus=3
   AND cntrct_sn=12767
   AND delng_sn=78414
   AND ddt_man='2026-11-11'
   AND cnnc_sn=205689
   AND NOT EXISTS (SELECT 1 FROM account WHERE delng_sn=78414)
   AND NOT EXISTS (
       SELECT 1
         FROM account_temp
        WHERE delng_sn=78414
           OR JSON_UNQUOTE(JSON_EXTRACT(json_data, '$.stock_sn'))='104874'
   );

SELECT ROW_COUNT() AS deleted_orphan_stock_log_rows;

SELECT l.log_sn,
       l.stock_sn,
       l.stock_sttus,
       l.cntrct_sn,
       (SELECT code_nm
          FROM code
         WHERE parnts_code='INVN_STTUS_CODE'
           AND code=l.cntrct_sn) AS warehouse,
       l.delng_sn,
       l.ddt_man,
       l.cnnc_sn
  FROM stock_log l
  JOIN (
      SELECT stock_sn, MAX(log_sn) AS max_log_sn
        FROM stock_log
       WHERE stock_sn=104874
       GROUP BY stock_sn
  ) latest ON latest.max_log_sn=l.log_sn;

COMMIT;
