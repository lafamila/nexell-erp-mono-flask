-- 한솔주공아파트 장기미수금 수금예정일 복원
-- taxbil_sn=11552, 3,500,000원 매출 세금계산서

START TRANSACTION;

SELECT taxbil_sn,
       cntrct_sn,
       delng_se_code,
       pblicte_trget_sn,
       pblicte_de,
       collct_de,
       splpc_am,
       vat,
       splpc_am + IFNULL(vat, 0) AS total
  FROM taxbil
 WHERE taxbil_sn=11552;

UPDATE taxbil
   SET collct_de='2026-09-30',
       update_dtm=NOW(),
       updater_id='nexell'
 WHERE taxbil_sn=11552
   AND cntrct_sn=13610
   AND delng_se_code='S'
   AND pblicte_trget_sn=1356
   AND pblicte_de='2026-09-01'
   AND collct_de='0000-00-00'
   AND splpc_am=3181819
   AND vat=318181;

SELECT ROW_COUNT() AS updated_taxbil_rows;

SELECT taxbil_sn,
       cntrct_sn,
       delng_se_code,
       pblicte_trget_sn,
       pblicte_de,
       collct_de,
       splpc_am,
       vat,
       splpc_am + IFNULL(vat, 0) AS total
  FROM taxbil
 WHERE taxbil_sn=11552;

COMMIT;
