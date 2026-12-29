-- 잘못 추가된 남천 stock_sn=103827 회수 로그를 원복한다.
-- 아래 조건과 일치하는 행이 최신 로그이고, 후행 연결 로그가 없을 때만 삭제한다.
DELETE rollback_log
  FROM stock_log rollback_log
  JOIN (
      SELECT stock_sn, MAX(log_sn) AS max_log_sn
        FROM stock_log
       WHERE stock_sn = 103827
       GROUP BY stock_sn
  ) latest
    ON latest.stock_sn = rollback_log.stock_sn
   AND latest.max_log_sn = rollback_log.log_sn
  LEFT JOIN stock_log downstream
    ON downstream.cnnc_sn = rollback_log.log_sn
 WHERE rollback_log.stock_sn = 103827
   AND rollback_log.stock_sttus = 1
   AND rollback_log.cntrct_sn = 2
   AND rollback_log.delng_sn IS NULL
   AND rollback_log.ddt_man = '2026-08-13'
   AND rollback_log.cnnc_sn = 202843
   AND downstream.log_sn IS NULL;

SELECT ROW_COUNT() AS deleted_rows;

SELECT log_sn,
       stock_sn,
       stock_sttus,
       cntrct_sn,
       delng_sn,
       DATE_FORMAT(ddt_man, '%Y-%m-%d') AS ddt_man,
       cnnc_sn
  FROM stock_log
 WHERE stock_sn = 103827
 ORDER BY log_sn;
