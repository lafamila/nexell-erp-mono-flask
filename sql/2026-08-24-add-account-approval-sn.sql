ALTER TABLE account
    ADD COLUMN approval_sn INT(11) NULL COMMENT '결재일련번호' AFTER delng_sn,
    ADD INDEX idx_account_approval_sn (approval_sn);
