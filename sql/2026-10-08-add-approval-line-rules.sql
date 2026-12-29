-- 품의서 유형/부서/조건별 결재라인 규칙
-- 기존 approval_auth 및 approval_member는 변경하지 않는다.
-- 이 마이그레이션을 적용한 이후 생성되는 문서만 rule snapshot을 기록한다.

CREATE TABLE IF NOT EXISTS approval_line_rule_key (
    key_sn BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    approval_ty_code INT(11) NOT NULL,
    dept_code VARCHAR(20) NOT NULL COMMENT '* = 공통 규칙',
    condition_code VARCHAR(50) NOT NULL DEFAULT 'DEFAULT',
    current_rule_sn BIGINT UNSIGNED NULL,
    lock_version INT UNSIGNED NOT NULL DEFAULT 0,
    regist_dtm DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    register_id VARCHAR(50) NOT NULL,
    update_dtm DATETIME NULL,
    updater_id VARCHAR(50) NULL,
    PRIMARY KEY (key_sn),
    UNIQUE KEY uq_approval_line_rule_key
        (approval_ty_code, dept_code, condition_code),
    KEY idx_approval_line_rule_current (current_rule_sn)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COMMENT='품의서 결재라인 규칙 head 및 동시성 버전';

CREATE TABLE IF NOT EXISTS approval_line_rule (
    rule_sn BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    key_sn BIGINT UNSIGNED NOT NULL,
    version_no INT UNSIGNED NOT NULL,
    chairman_delegate_at TINYINT(1) NOT NULL
        COMMENT '1=회장 실제 승인 생략(가상 전결), 0=회장 실제 최종 승인',
    inherit_at TINYINT(1) NOT NULL DEFAULT 0
        COMMENT '1=이 revision부터 exact override를 사용하지 않고 상위 규칙 상속',
    change_reason VARCHAR(500) NOT NULL,
    regist_dtm DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    register_id VARCHAR(50) NOT NULL,
    PRIMARY KEY (rule_sn),
    UNIQUE KEY uq_approval_line_rule_version (key_sn, version_no),
    KEY idx_approval_line_rule_key (key_sn),
    CONSTRAINT chk_approval_line_rule_delegate
        CHECK (chairman_delegate_at IN (0, 1)),
    CONSTRAINT chk_approval_line_rule_inherit
        CHECK (inherit_at IN (0, 1))
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COMMENT='append-only 품의서 결재라인 규칙 revision';

CREATE TABLE IF NOT EXISTS approval_line_rule_step (
    step_sn BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    rule_sn BIGINT UNSIGNED NOT NULL,
    reg_type TINYINT NOT NULL COMMENT '0=협조, 1=결재, 2=수신',
    sequence_order INT UNSIGNED NULL
        COMMENT '결재/협조가 공유하는 실제 실행순서',
    recipient_order INT UNSIGNED NULL COMMENT '수신 표시순서',
    target_type VARCHAR(20) NOT NULL COMMENT 'MEMBER 또는 TEAM_LEADER',
    target_mber_sn INT(11) NULL COMMENT 'target_type=MEMBER일 때 회원번호',
    PRIMARY KEY (step_sn),
    UNIQUE KEY uq_approval_line_rule_sequence (rule_sn, sequence_order),
    UNIQUE KEY uq_approval_line_rule_recipient (rule_sn, recipient_order),
    KEY idx_approval_line_rule_step_rule (rule_sn),
    KEY idx_approval_line_rule_step_member (target_mber_sn),
    CONSTRAINT chk_approval_line_rule_step_role
        CHECK (reg_type IN (0, 1, 2)),
    CONSTRAINT chk_approval_line_rule_step_order
        CHECK (
            (reg_type IN (0, 1) AND sequence_order IS NOT NULL AND recipient_order IS NULL)
            OR
            (reg_type = 2 AND sequence_order IS NULL AND recipient_order IS NOT NULL)
        ),
    CONSTRAINT chk_approval_line_rule_step_target
        CHECK (
            (target_type = 'MEMBER' AND target_mber_sn IS NOT NULL)
            OR
            (target_type = 'TEAM_LEADER' AND target_mber_sn IS NULL)
        )
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COMMENT='품의서 결재/협조 전역순서 및 수신순서';

-- MariaDB 11의 IF NOT EXISTS를 사용해 재실행 가능하게 한다.
ALTER TABLE approval
    ADD COLUMN IF NOT EXISTS approval_line_rule_sn BIGINT UNSIGNED NULL
        COMMENT '생성 당시 적용된 approval_line_rule revision' AFTER approval_ty_code,
    ADD COLUMN IF NOT EXISTS chairman_delegate_at TINYINT(1) NULL
        COMMENT '1=가상 전결, 0=회장 실제 승인, NULL=레거시 추론' AFTER approval_line_rule_sn;

ALTER TABLE approval
    ADD INDEX IF NOT EXISTS idx_approval_line_rule_sn (approval_line_rule_sn);

-- 배포 확인용. 기존 문서는 두 snapshot 값이 NULL이어야 한다.
SELECT COUNT(*) AS legacy_approval_count
  FROM approval
 WHERE approval_line_rule_sn IS NULL
   AND chairman_delegate_at IS NULL;
