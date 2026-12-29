-- 2026-09-13 백업 기준
-- KCC 해운대 우동 오피스텔(cntrct_sn=1940) 공사변경 품의(approval_sn=15365)에서
-- 계약수량(cnt_dlnt)과 매입단가(dlamt)가 뒤바뀐 13개 장비 행을 교정한다.
START TRANSACTION;

DROP TEMPORARY TABLE IF EXISTS tmp_haeundae_equipment_fix;
CREATE TEMPORARY TABLE tmp_haeundae_equipment_fix (
    equip_sn INT PRIMARY KEY,
    model_no VARCHAR(200) NOT NULL,
    old_cnt_dlnt INT NOT NULL,
    old_dlamt INT NOT NULL,
    new_cnt_dlnt INT NOT NULL,
    new_dlamt INT NOT NULL
);

INSERT INTO tmp_haeundae_equipment_fix
    (equip_sn, model_no, old_cnt_dlnt, old_dlamt, new_cnt_dlnt, new_dlamt)
VALUES
    (5958, 'AJ040MB1PBC1',  215325,       120, 120,  215325),
    (5959, 'AJ040MB1PBC1',  234465,         2,   2,  234465),
    (5960, 'AJ040MXHNBC1',  754600,        91,  91,  754600),
    (5961, 'AJ040MXHNBC1',  799876,        29,  29,  799876),
    (5962, 'AJ050MXHNBC1', 1072610,        35,  35, 1072610),
    (5963, 'AJ050MXHNBC1', 1136751,        15,  15, 1136751),
    (5964, 'AJ072MB1PBC1',  308385,       120, 120,  308385),
    (5965, 'AJ072MB1PBC1',  335797,         2,   2,  335797),
    (5966, 'AR-EC05',        12397,       793, 793,   12397),
    (5967, 'PC1BWSK3N',      94864,       120, 120,   94864),
    (5968, 'PC1MWSK3N',      51975,         2,   2,   51975),
    (5969, 'PC1MWSK3N',      56595,       286, 286,   56595),
    (5970, 'PC1NWSK3N',      64680,       245, 245,   64680);

SELECT e.equip_sn,
       e.model_no,
       e.cnt_dlnt AS before_cnt_dlnt,
       e.dlamt AS before_dlamt,
       e.samt
  FROM expect_equipment e
  JOIN tmp_haeundae_equipment_fix f ON f.equip_sn=e.equip_sn
 WHERE e.cntrct_sn=1940
 ORDER BY e.equip_sn;

UPDATE expect_equipment e
JOIN tmp_haeundae_equipment_fix f ON f.equip_sn=e.equip_sn
   SET e.cnt_dlnt=f.new_cnt_dlnt,
       e.dlamt=f.new_dlamt
 WHERE e.cntrct_sn=1940
   AND BINARY e.model_no=BINARY f.model_no
   AND e.cnt_dlnt=f.old_cnt_dlnt
   AND e.dlamt=f.old_dlamt
   AND e.samt=f.new_cnt_dlnt*f.new_dlamt;

SELECT ROW_COUNT() AS updated_expect_equipment_rows;

UPDATE approval
   SET approval_data=JSON_SET(
       approval_data,
       '$."cnt_dlnt[]"[14]', '120', '$."dlamt[]"[14]', '215,325',
       '$."cnt_dlnt[]"[15]', '2',   '$."dlamt[]"[15]', '234,465',
       '$."cnt_dlnt[]"[16]', '91',  '$."dlamt[]"[16]', '754,600',
       '$."cnt_dlnt[]"[17]', '29',  '$."dlamt[]"[17]', '799,876',
       '$."cnt_dlnt[]"[18]', '35',  '$."dlamt[]"[18]', '1,072,610',
       '$."cnt_dlnt[]"[19]', '15',  '$."dlamt[]"[19]', '1,136,751',
       '$."cnt_dlnt[]"[20]', '120', '$."dlamt[]"[20]', '308,385',
       '$."cnt_dlnt[]"[21]', '2',   '$."dlamt[]"[21]', '335,797',
       '$."cnt_dlnt[]"[22]', '793', '$."dlamt[]"[22]', '12,397',
       '$."cnt_dlnt[]"[23]', '120', '$."dlamt[]"[23]', '94,864',
       '$."cnt_dlnt[]"[24]', '2',   '$."dlamt[]"[24]', '51,975',
       '$."cnt_dlnt[]"[25]', '286', '$."dlamt[]"[25]', '56,595',
       '$."cnt_dlnt[]"[26]', '245', '$."dlamt[]"[26]', '64,680'
   )
 WHERE approval_sn=15365
   AND approval_ty_code=74
   AND JSON_UNQUOTE(JSON_EXTRACT(approval_data, '$.cntrct_sn'))='1940';

SELECT ROW_COUNT() AS updated_approval_rows;

SELECT e.equip_sn,
       e.model_no,
       e.cnt_dlnt AS corrected_cnt_dlnt,
       e.dlamt AS corrected_dlamt,
       e.samt,
       e.cnt_dlnt*e.dlamt AS verified_samt
  FROM expect_equipment e
  JOIN tmp_haeundae_equipment_fix f ON f.equip_sn=e.equip_sn
 WHERE e.cntrct_sn=1940
 ORDER BY e.equip_sn;

SELECT JSON_UNQUOTE(JSON_EXTRACT(approval_data, '$."cnt_dlnt[]"[14]')) AS approval_cnt_dlnt_sample,
       JSON_UNQUOTE(JSON_EXTRACT(approval_data, '$."dlamt[]"[14]')) AS approval_dlamt_sample
  FROM approval
 WHERE approval_sn=15365;

DROP TEMPORARY TABLE tmp_haeundae_equipment_fix;
COMMIT;
