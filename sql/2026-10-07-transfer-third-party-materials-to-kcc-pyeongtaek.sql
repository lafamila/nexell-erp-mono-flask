-- 2026-10-06 백업 기준 타사자재 이관
-- 대상: KCC 평택 사무3동(cntrct_sn=12679, prjct_sn=10904, bcnc_sn=10)
START TRANSACTION;

DROP TEMPORARY TABLE IF EXISTS tmp_material_transfer;
CREATE TEMPORARY TABLE tmp_material_transfer (
    delng_sn INT PRIMARY KEY,
    expected_delng_se_code VARBINARY(20) NOT NULL,
    expected_cntrct_sn INT NOT NULL,
    expected_prjct_sn INT NOT NULL,
    expected_bcnc_sn INT NOT NULL,
    expected_delng_ty_code VARBINARY(20) NOT NULL,
    expected_cnnc_sn INT NULL,
    expected_date DATE NOT NULL,
    expected_model_no VARBINARY(600) NOT NULL,
    expected_dlnt INT NOT NULL,
    expected_dlamt DECIMAL(15, 2) NOT NULL,
    new_bcnc_sn INT NOT NULL
);

INSERT INTO tmp_material_transfer
    (delng_sn, expected_delng_se_code, expected_cntrct_sn, expected_prjct_sn,
     expected_bcnc_sn, expected_delng_ty_code, expected_cnnc_sn,
     expected_date, expected_model_no, expected_dlnt, expected_dlamt, new_bcnc_sn)
VALUES
    -- 효성 종로 숭인동: 금성전설산업자재(04/07), 6,050,000원
    (70128, 'P', 13038, 11024, 355, '4',  NULL,  '2026-04-29', '금성전설산업자재(04/07)', 1,  6050000, 355),
    (70129, 'S', 13038, 11024,   9, '12', 70128, '2026-04-29', '금성전설산업자재(04/07)', 1,  6050000,  10),

    -- 효성 종로 숭인동: 스마트에어(4/30), 12,886,430원
    (71461, 'P', 13038, 11024, 355, '4',  NULL,  '2026-05-28', '스마트에어(4/30)', 1, 12886430, 355),
    (71462, 'S', 13038, 11024,   9, '12', 71461, '2026-05-28', '스마트에어(4/30)', 1, 12886430,  10),

    -- KCC 성수동 삼원: 스마트에어자재(06/30), 12,100,000원
    (74345, 'P', 12965, 10996, 355, '4',  NULL,  '2026-07-30', '스마트에어자재(06/30)', 1, 12100000, 355),
    (74346, 'S', 12965, 10996,  10, '12', 74345, '2026-07-30', '스마트에어자재(06/30)', 1, 12100000,  10);

SELECT a.delng_sn,
       a.delng_se_code,
       a.cntrct_sn AS before_cntrct_sn,
       a.prjct_sn AS before_prjct_sn,
       a.bcnc_sn AS before_bcnc_sn,
       a.model_no,
       a.dlnt,
       a.dlamt,
       a.cnnc_sn
  FROM account a
  JOIN tmp_material_transfer t ON t.delng_sn=a.delng_sn
 ORDER BY a.delng_sn;

SET @matched_rows := (
    SELECT COUNT(*)
      FROM account a
      JOIN tmp_material_transfer t ON t.delng_sn=a.delng_sn
     WHERE BINARY a.delng_se_code=t.expected_delng_se_code
       AND a.cntrct_sn=t.expected_cntrct_sn
       AND a.prjct_sn=t.expected_prjct_sn
       AND a.bcnc_sn=t.expected_bcnc_sn
       AND BINARY a.delng_ty_code=t.expected_delng_ty_code
       AND a.cnnc_sn <=> t.expected_cnnc_sn
       AND IF(a.delng_se_code='P', a.ddt_man, a.dlivy_de)=t.expected_date
       AND BINARY a.model_no=t.expected_model_no
       AND a.dlnt=t.expected_dlnt
       AND a.dlamt=t.expected_dlamt
);

SELECT @matched_rows AS matched_rows_before_update;

UPDATE account a
JOIN tmp_material_transfer t ON t.delng_sn=a.delng_sn
   SET a.cntrct_sn=12679,
       a.prjct_sn=10904,
       a.bcnc_sn=t.new_bcnc_sn,
       a.update_dtm=NOW(),
       a.updater_id='SYSTEM'
 WHERE @matched_rows=6
   AND BINARY a.delng_se_code=t.expected_delng_se_code
   AND a.cntrct_sn=t.expected_cntrct_sn
   AND a.prjct_sn=t.expected_prjct_sn
   AND a.bcnc_sn=t.expected_bcnc_sn
   AND BINARY a.delng_ty_code=t.expected_delng_ty_code
   AND a.cnnc_sn <=> t.expected_cnnc_sn
   AND IF(a.delng_se_code='P', a.ddt_man, a.dlivy_de)=t.expected_date
   AND BINARY a.model_no=t.expected_model_no
   AND a.dlnt=t.expected_dlnt
   AND a.dlamt=t.expected_dlamt;

SELECT ROW_COUNT() AS updated_account_rows;

SELECT a.delng_sn,
       a.delng_se_code,
       a.cntrct_sn AS after_cntrct_sn,
       a.prjct_sn AS after_prjct_sn,
       a.bcnc_sn AS after_bcnc_sn,
       a.model_no,
       a.dlnt,
       a.dlamt,
       a.cnnc_sn
  FROM account a
  JOIN tmp_material_transfer t ON t.delng_sn=a.delng_sn
 ORDER BY a.delng_sn;

DROP TEMPORARY TABLE tmp_material_transfer;
COMMIT;
