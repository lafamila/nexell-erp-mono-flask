-- 입출금관리 공통 비고
ALTER TABLE rcppay
    ADD COLUMN IF NOT EXISTS rm VARCHAR(255) NULL
        COMMENT '입출금 입력 비고' AFTER rm_2;

SELECT column_name, column_type, is_nullable
  FROM information_schema.columns
 WHERE table_schema=DATABASE()
   AND table_name='rcppay'
   AND column_name='rm';
