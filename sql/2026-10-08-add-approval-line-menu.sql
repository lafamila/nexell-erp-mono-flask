-- 시스템 > 결재라인 메뉴 및 권한
-- author_sn=1은 현재 DB에서 "시스템관리자/CEO" 통합 권한이다.

INSERT INTO menu (
    ctmmny_sn,
    parnts_menu_sn,
    menu_nm,
    menu_icon,
    menu_adres,
    menu_level,
    menu_ordr,
    use_at,
    regist_dtm,
    register_id
)
SELECT
    1,
    16,
    '결재라인',
    '',
    '/approval/line-admin',
    2,
    105,
    'Y',
    NOW(),
    'nexell'
FROM DUAL
WHERE NOT EXISTS (
    SELECT 1
      FROM menu
     WHERE ctmmny_sn=1
       AND menu_adres='/approval/line-admin'
);

SET @approval_line_menu_sn := (
    SELECT menu_sn
      FROM menu
     WHERE ctmmny_sn=1
       AND menu_adres='/approval/line-admin'
     ORDER BY menu_sn
     LIMIT 1
);

INSERT INTO author_menu (
    ctmmny_sn,
    author_sn,
    menu_sn,
    use_at,
    write_at,
    regist_dtm,
    register_id
)
SELECT
    1,
    a.author_sn,
    @approval_line_menu_sn,
    IF(a.author_sn=1, 'Y', 'N'),
    IF(a.author_sn=1, 'Y', 'N'),
    NOW(),
    'nexell'
FROM author a
WHERE NOT EXISTS (
    SELECT 1
      FROM author_menu am
     WHERE am.ctmmny_sn=1
       AND am.author_sn=a.author_sn
       AND am.menu_sn=@approval_line_menu_sn
);

-- 배포 확인용
SELECT m.menu_sn,
       m.menu_nm,
       m.menu_adres,
       a.author_nm,
       am.use_at,
       am.write_at
  FROM menu m
  JOIN author_menu am ON am.ctmmny_sn=m.ctmmny_sn AND am.menu_sn=m.menu_sn
  JOIN author a ON a.author_sn=am.author_sn
 WHERE m.ctmmny_sn=1
   AND m.menu_adres='/approval/line-admin'
 ORDER BY a.author_sn;
