"""Versioned approval-line rules and resolver.

This module deliberately does not mutate legacy ``approval_auth`` data.  When
the rule schema has not been installed, :func:`resolve_rule` returns a
``configured=False`` result so the caller can continue through the existing
hard-coded approval flow.
"""

from __future__ import absolute_import

import datetime

from flask import g


CHAIRMAN_MBER_SN = 4
DEFAULT_CONDITION = "DEFAULT"
COMMON_DEPT_CODE = "*"

EXPENSE_APPROVAL_TYPES = {75, 76, 77}
LEAVE_APPROVAL_TYPES = {22, 56, 57}
TRAVEL_APPROVAL_TYPES = {20, 53, 54}

CONDITION_DEFINITIONS = {
    DEFAULT_CONDITION: "기본",
    "EXPENSE_LT_50000": "지출금액 50,000원 미만",
    "EXPENSE_50000_99999": "지출금액 50,000원 이상 100,000원 미만",
    "EXPENSE_GTE_100000": "지출금액 100,000원 이상",
    "LEAVE_MANAGER": "휴가 대상자 직책 200",
    "LEAVE_NON_MANAGER": "휴가 대상자 직책 200 이외",
    "ST_SPECIAL": "영업팀(ST) 특수라인",
    "TRAVEL_REQUIRED_COOP": "출장 필수 협조라인",
}


class ApprovalLineError(Exception):
    status_code = 400

    def __init__(self, message, details=None):
        super(ApprovalLineError, self).__init__(message)
        self.message = message
        self.details = details or {}

    def as_dict(self):
        return {
            "status": False,
            "message": self.message,
            "details": self.details,
        }


class ApprovalLineValidationError(ApprovalLineError):
    status_code = 400


class ApprovalLineConflictError(ApprovalLineError):
    status_code = 409


class ApprovalLineSchemaUnavailableError(ApprovalLineError):
    status_code = 503


def _as_int(value, field_name, allow_none=False):
    if allow_none and value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ApprovalLineValidationError(
            "{} 값이 올바르지 않습니다.".format(field_name),
            {"field": field_name},
        )


def _as_bool(value, field_name):
    if value in (True, 1, "1", "Y", "y", "true", "True"):
        return True
    if value in (False, 0, "0", "N", "n", "false", "False"):
        return False
    raise ApprovalLineValidationError(
        "{} 값은 ON/OFF 중 하나여야 합니다.".format(field_name),
        {"field": field_name},
    )


def _serialise(value):
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value


def _normalise_row(row):
    if row is None:
        return None
    return {key: _serialise(value) for key, value in row.items()}


def schema_available():
    """Return True only when all rule tables and approval snapshot columns exist."""
    g.curs.execute(
        """SELECT COUNT(*) AS table_count
             FROM information_schema.tables
            WHERE table_schema=DATABASE()
              AND table_name IN (
                    'approval_line_rule_key',
                    'approval_line_rule',
                    'approval_line_rule_step'
              )"""
    )
    table_count = int(g.curs.fetchone()["table_count"])
    if table_count != 3:
        return False

    g.curs.execute(
        """SELECT COUNT(*) AS column_count
             FROM information_schema.columns
            WHERE table_schema=DATABASE()
              AND table_name='approval'
              AND column_name IN (
                    'approval_line_rule_sn',
                    'chairman_delegate_at'
              )"""
    )
    return int(g.curs.fetchone()["column_count"]) == 2


def supported_conditions(approval_ty_code):
    approval_ty_code = _as_int(approval_ty_code, "approval_ty_code")
    codes = [DEFAULT_CONDITION]
    if approval_ty_code in EXPENSE_APPROVAL_TYPES:
        codes.extend(
            [
                "EXPENSE_LT_50000",
                "EXPENSE_50000_99999",
                "EXPENSE_GTE_100000",
            ]
        )
    if approval_ty_code in LEAVE_APPROVAL_TYPES:
        codes.extend(["LEAVE_MANAGER", "LEAVE_NON_MANAGER"])
    if approval_ty_code in TRAVEL_APPROVAL_TYPES:
        codes.append("TRAVEL_REQUIRED_COOP")
    # ST_SPECIAL is selected by the drafter's department, not by document data.
    codes.append("ST_SPECIAL")
    return [
        {"code": code, "label": CONDITION_DEFINITIONS[code]}
        for code in codes
    ]


def _validate_key(approval_ty_code, dept_code, condition_code):
    approval_ty_code = _as_int(approval_ty_code, "approval_ty_code")
    dept_code = str(dept_code or "").strip().upper()
    condition_code = str(condition_code or DEFAULT_CONDITION).strip().upper()
    if not dept_code:
        raise ApprovalLineValidationError("부서를 선택해 주세요.", {"field": "dept_code"})

    g.curs.execute(
        """SELECT COUNT(*) AS cnt
             FROM code
            WHERE parnts_code='APPROVAL_TY_CODE'
              AND use_at='Y'
              AND code=%s""",
        approval_ty_code,
    )
    if int(g.curs.fetchone()["cnt"]) != 1:
        raise ApprovalLineValidationError("사용 중인 품의서 유형이 아닙니다.")

    if dept_code != COMMON_DEPT_CODE:
        g.curs.execute(
            """SELECT COUNT(*) AS cnt
                 FROM code
                WHERE parnts_code='DEPT_CODE'
                  AND use_at='Y'
                  AND code=%s""",
            dept_code,
        )
        if int(g.curs.fetchone()["cnt"]) != 1:
            raise ApprovalLineValidationError("사용 중인 부서코드가 아닙니다.")

    allowed_conditions = {
        item["code"] for item in supported_conditions(approval_ty_code)
    }
    if condition_code not in allowed_conditions:
        raise ApprovalLineValidationError(
            "이 품의서 유형에서 지원하지 않는 조건입니다.",
            {"condition_code": condition_code},
        )
    return approval_ty_code, dept_code, condition_code


def _parse_amount(value):
    if value in (None, ""):
        return 0
    text = str(value).replace(",", "").strip()
    try:
        return int(float(text))
    except (TypeError, ValueError):
        raise ApprovalLineValidationError("금액 형식이 올바르지 않습니다.")


def determine_condition_code(
    approval_ty_code,
    dept_code,
    approval_data=None,
    subject_mber_sn=None,
):
    """Resolve the finite condition variant used by the current legacy rules."""
    approval_ty_code = _as_int(approval_ty_code, "approval_ty_code")
    dept_code = str(dept_code or "").strip().upper()
    approval_data = approval_data or {}

    if dept_code == "ST":
        return "ST_SPECIAL"
    if approval_ty_code in EXPENSE_APPROVAL_TYPES:
        amount = _parse_amount(approval_data.get("amount", 0))
        if amount < 50000:
            return "EXPENSE_LT_50000"
        if amount < 100000:
            return "EXPENSE_50000_99999"
        return "EXPENSE_GTE_100000"
    if approval_ty_code in LEAVE_APPROVAL_TYPES:
        subject_mber_sn = subject_mber_sn or approval_data.get("mber_sn")
        if subject_mber_sn:
            g.curs.execute(
                "SELECT rspofc_code FROM member WHERE mber_sn=%s",
                _as_int(subject_mber_sn, "subject_mber_sn"),
            )
            member = g.curs.fetchone()
            if member and str(member.get("rspofc_code") or "") == "200":
                return "LEAVE_MANAGER"
        return "LEAVE_NON_MANAGER"
    if approval_ty_code in TRAVEL_APPROVAL_TYPES:
        return "TRAVEL_REQUIRED_COOP"
    return DEFAULT_CONDITION


def get_meta():
    """Return all select-box data required by the administration page."""
    g.curs.execute(
        """SELECT CAST(c.code AS UNSIGNED) AS approval_ty_code,
                  c.code_nm AS approval_ty_nm,
                  c.code_dc AS approval_ty_dc,
                  c.code_ordr,
                  CASE c.code_ordr
                      WHEN 1 THEN '공조'
                      WHEN 2 THEN '빌트인 직납'
                      WHEN 3 THEN '빌트인 수수료'
                      WHEN 4 THEN '신재생'
                      ELSE '기타'
                  END AS approval_dept_nm,
                  c.estn_code_a AS parent_code,
                  p.code_nm AS parent_nm,
                  p.estn_code_a AS top_parent_code,
                  top_code.code_nm AS top_parent_nm,
                  c.estn_code_b AS template_url
             FROM code c
        LEFT JOIN code p
               ON p.parnts_code='APPROVAL_TTY_CODE'
              AND p.code=c.estn_code_a
        LEFT JOIN code top_code
               ON top_code.parnts_code='APPROVAL_SE_CODE'
              AND top_code.code=p.estn_code_a
            WHERE c.parnts_code='APPROVAL_TY_CODE'
              AND c.use_at='Y'
         ORDER BY p.estn_code_a, c.estn_code_a, c.code_ordr, c.code"""
    )
    approval_types = [_normalise_row(row) for row in g.curs.fetchall(transform=False)]

    g.curs.execute(
        """SELECT code AS dept_code, code_nm AS dept_nm, code_ordr
             FROM code
            WHERE parnts_code='DEPT_CODE'
              AND use_at='Y'
         ORDER BY code_ordr, code"""
    )
    departments = [
        {"dept_code": COMMON_DEPT_CODE, "dept_nm": "공통", "code_ordr": -1}
    ]
    departments.extend(_normalise_row(row) for row in g.curs.fetchall(transform=False))

    g.curs.execute(
        """SELECT m.mber_sn,
                  m.mber_nm,
                  m.dept_code,
                  m.ofcps_code,
                  m.rspofc_code,
                  dc.code_nm AS dept_nm,
                  oc.code_nm AS ofcps_nm
             FROM member m
        LEFT JOIN code dc
               ON dc.parnts_code='DEPT_CODE' AND dc.code=m.dept_code
        LEFT JOIN code oc
               ON oc.parnts_code='OFCPS_CODE' AND oc.code=m.ofcps_code
            WHERE m.mber_sttus_code='H'
         ORDER BY dc.code_ordr, m.mber_nm, m.mber_sn"""
    )
    members = [_normalise_row(row) for row in g.curs.fetchall(transform=False)]

    condition_map = {
        str(item["approval_ty_code"]): supported_conditions(item["approval_ty_code"])
        for item in approval_types
    }
    conditions = []
    for condition_code, condition_nm in CONDITION_DEFINITIONS.items():
        conditions.append(
            {
                "condition_code": condition_code,
                "condition_nm": condition_nm,
                "code": condition_code,
                "label": condition_nm,
                "approval_ty_codes": [
                    int(code)
                    for code, items in condition_map.items()
                    if condition_code in {item["code"] for item in items}
                ],
            }
        )
    return {
        "schema_available": schema_available(),
        "approval_types": approval_types,
        "departments": departments,
        "members": members,
        # ``conditions`` stays a flat array for the existing Select2 helper;
        # the map lets the page restrict that array after a type is selected.
        "conditions": conditions,
        "approval_type_conditions": condition_map,
        "target_types": [
            {"code": "MEMBER", "label": "직원"},
            {"code": "TEAM_LEADER", "label": "작성자 소속 팀장"},
        ],
        "chairman_mber_sn": CHAIRMAN_MBER_SN,
    }


def _canonical_steps(steps, chairman_delegate_at):
    if not isinstance(steps, list):
        raise ApprovalLineValidationError("결재라인 단계는 배열이어야 합니다.")

    canonical = []
    for index, source in enumerate(steps):
        if not isinstance(source, dict):
            raise ApprovalLineValidationError("결재라인 단계 형식이 올바르지 않습니다.")
        reg_type = _as_int(source.get("reg_type"), "reg_type")
        if reg_type not in (0, 1, 2):
            raise ApprovalLineValidationError("역할은 협조/결재/수신만 가능합니다.")
        target_type = str(source.get("target_type") or "MEMBER").strip().upper()
        if target_type not in ("MEMBER", "TEAM_LEADER"):
            raise ApprovalLineValidationError("지원하지 않는 결재 대상 유형입니다.")
        target_mber_sn = _as_int(
            source.get("target_mber_sn", source.get("mber_sn")),
            "target_mber_sn",
            allow_none=True,
        )
        if target_type == "MEMBER" and not target_mber_sn:
            raise ApprovalLineValidationError("직원 단계에는 직원을 지정해야 합니다.")
        if target_type == "TEAM_LEADER" and target_mber_sn is not None:
            raise ApprovalLineValidationError("팀장 동적 단계에는 직원을 함께 지정할 수 없습니다.")

        if reg_type in (0, 1):
            order = _as_int(source.get("sequence_order", index + 1), "sequence_order")
            sequence_order, recipient_order = order, None
        else:
            order = _as_int(source.get("recipient_order", index + 1), "recipient_order")
            sequence_order, recipient_order = None, order

        canonical.append(
            {
                "reg_type": reg_type,
                "sequence_order": sequence_order,
                "recipient_order": recipient_order,
                "target_type": target_type,
                "target_mber_sn": target_mber_sn,
            }
        )

    execution = sorted(
        (step for step in canonical if step["reg_type"] in (0, 1)),
        key=lambda step: step["sequence_order"],
    )
    recipients = sorted(
        (step for step in canonical if step["reg_type"] == 2),
        key=lambda step: step["recipient_order"],
    )
    if [step["sequence_order"] for step in execution] != list(range(1, len(execution) + 1)):
        raise ApprovalLineValidationError("결재·협조 순서는 1부터 연속되어야 합니다.")
    if [step["recipient_order"] for step in recipients] != list(range(1, len(recipients) + 1)):
        raise ApprovalLineValidationError("수신 순서는 1부터 연속되어야 합니다.")
    if not any(step["reg_type"] == 1 for step in execution):
        raise ApprovalLineValidationError("실제 결재 단계를 한 명 이상 지정해야 합니다.")

    member_targets = [
        step["target_mber_sn"]
        for step in canonical
        if step["target_type"] == "MEMBER"
    ]
    if len(member_targets) != len(set(member_targets)):
        raise ApprovalLineValidationError("같은 직원을 여러 역할에 중복 지정할 수 없습니다.")
    dynamic_targets = [step for step in canonical if step["target_type"] == "TEAM_LEADER"]
    if len(dynamic_targets) > 1:
        raise ApprovalLineValidationError("팀장 동적 단계는 한 번만 지정할 수 있습니다.")

    if chairman_delegate_at:
        if CHAIRMAN_MBER_SN in member_targets:
            raise ApprovalLineValidationError(
                "전결 ON일 때 회장은 실제 결재·협조·수신 단계에 포함할 수 없습니다."
            )
    else:
        final_step = execution[-1] if execution else None
        if not final_step or not (
            final_step["reg_type"] == 1
            and final_step["target_type"] == "MEMBER"
            and final_step["target_mber_sn"] == CHAIRMAN_MBER_SN
        ):
            raise ApprovalLineValidationError(
                "전결 OFF일 때 회장을 실제 실행순서의 마지막 결재자로 지정해야 합니다."
            )
        chairman_steps = [
            step
            for step in canonical
            if step["target_type"] == "MEMBER"
            and step["target_mber_sn"] == CHAIRMAN_MBER_SN
        ]
        if len(chairman_steps) != 1:
            raise ApprovalLineValidationError("회장은 마지막 실제 결재 단계에만 지정할 수 있습니다.")

    if member_targets:
        placeholders = ",".join(["%s"] * len(member_targets))
        g.curs.execute(
            """SELECT mber_sn
                 FROM member
                WHERE mber_sttus_code='H'
                  AND mber_sn IN ({})""".format(placeholders),
            member_targets,
        )
        active = {int(row["mber_sn"]) for row in g.curs.fetchall()}
        inactive = sorted(set(member_targets) - active)
        if inactive:
            raise ApprovalLineValidationError(
                "퇴사자 또는 존재하지 않는 직원은 지정할 수 없습니다.",
                {"mber_sns": inactive},
            )
    return execution + recipients


def _member_rows(member_sns):
    member_sns = sorted({int(value) for value in member_sns if value not in (None, "")})
    if not member_sns:
        return {}
    placeholders = ",".join(["%s"] * len(member_sns))
    g.curs.execute(
        """SELECT m.mber_sn,
                  m.mber_nm,
                  m.dept_code,
                  m.mber_sttus_code,
                  dc.code_nm AS dept_nm,
                  oc.code_nm AS ofcps_nm
             FROM member m
        LEFT JOIN code dc
               ON dc.parnts_code='DEPT_CODE' AND dc.code=m.dept_code
        LEFT JOIN code oc
               ON oc.parnts_code='OFCPS_CODE' AND oc.code=m.ofcps_code
            WHERE m.mber_sn IN ({})""".format(placeholders),
        member_sns,
    )
    return {
        int(row["mber_sn"]): _normalise_row(row)
        for row in g.curs.fetchall(transform=False)
    }


def _resolve_team_leader(dept_code):
    if not dept_code or dept_code == COMMON_DEPT_CODE:
        return None
    g.curs.execute(
        """SELECT mber_sn
             FROM member
            WHERE dept_code=%s
              AND mber_sttus_code='H'
              AND rspofc_code='150'
         ORDER BY mber_sn
            LIMIT 1""",
        dept_code,
    )
    row = g.curs.fetchone()
    # Preserve the existing get_team_leader fallback.
    return int(row["mber_sn"]) if row else 63


def _decorate_steps(steps, dept_code):
    resolved = []
    member_sns = []
    for source in steps:
        step = dict(source)
        if step["target_type"] == "TEAM_LEADER":
            step["resolved_mber_sn"] = _resolve_team_leader(dept_code)
            step["resolved"] = step["resolved_mber_sn"] is not None
        else:
            step["resolved_mber_sn"] = int(step["target_mber_sn"])
            step["resolved"] = True
        if step["resolved_mber_sn"] is not None:
            member_sns.append(step["resolved_mber_sn"])
        resolved.append(step)

    member_map = _member_rows(member_sns)
    seen = set()
    for step in resolved:
        mber_sn = step["resolved_mber_sn"]
        if mber_sn is None:
            step.update(
                {
                    "mber_sn": None,
                    "mber_nm": "작성자 소속 팀장",
                    "dept_nm": "",
                    "ofcps_nm": "",
                }
            )
            continue
        if mber_sn in seen:
            raise ApprovalLineValidationError(
                "동적 팀장 해석 결과 같은 직원이 여러 역할에 중복됩니다.",
                {"mber_sn": mber_sn},
            )
        seen.add(mber_sn)
        member = member_map.get(mber_sn)
        if not member or member.get("mber_sttus_code") != "H":
            raise ApprovalLineValidationError(
                "결재라인에 퇴사자 또는 존재하지 않는 직원이 포함되어 있습니다.",
                {"mber_sn": mber_sn},
            )
        step.update(
            {
                "mber_sn": mber_sn,
                "mber_nm": member.get("mber_nm"),
                "dept_nm": member.get("dept_nm"),
                "ofcps_nm": member.get("ofcps_nm"),
            }
        )
    return resolved


def _load_rule(rule_sn, dept_code=None):
    if not rule_sn:
        return None
    g.curs.execute(
        """SELECT r.rule_sn,
                  r.key_sn,
                  r.version_no,
                  r.chairman_delegate_at,
                  r.inherit_at,
                  r.change_reason,
                  r.regist_dtm,
                  r.register_id,
                  k.approval_ty_code,
                  k.dept_code,
                  k.condition_code,
                  k.lock_version
             FROM approval_line_rule r
             JOIN approval_line_rule_key k ON k.key_sn=r.key_sn
            WHERE r.rule_sn=%s""",
        rule_sn,
    )
    rule = _normalise_row(g.curs.fetchone(transform=False))
    if not rule:
        return None
    g.curs.execute(
        """SELECT s.step_sn,
                  s.reg_type,
                  s.sequence_order,
                  s.recipient_order,
                  s.target_type,
                  s.target_mber_sn
             FROM approval_line_rule_step s
            WHERE s.rule_sn=%s
         ORDER BY CASE WHEN s.reg_type IN (0, 1) THEN 0 ELSE 1 END,
                  s.sequence_order,
                  s.recipient_order,
                  s.step_sn""",
        rule_sn,
    )
    steps = [_normalise_row(row) for row in g.curs.fetchall(transform=False)]
    rule["chairman_delegate_at"] = bool(rule["chairman_delegate_at"])
    rule["chairman_delegate"] = rule["chairman_delegate_at"]
    rule["inherit_at"] = bool(rule["inherit_at"])
    rule["approval_line_rule_sn"] = rule["rule_sn"]
    rule["version"] = rule["version_no"]
    rule["steps"] = steps
    if not rule["inherit_at"]:
        rule["resolved_steps"] = _decorate_steps(
            steps,
            dept_code or rule["dept_code"],
        )
    else:
        rule["resolved_steps"] = []
    return rule


def _candidate_keys(approval_ty_code, dept_code, condition_code):
    candidates = [
        (approval_ty_code, dept_code, condition_code),
        (approval_ty_code, dept_code, DEFAULT_CONDITION),
        (approval_ty_code, COMMON_DEPT_CODE, condition_code),
        (approval_ty_code, COMMON_DEPT_CODE, DEFAULT_CONDITION),
    ]
    result = []
    seen = set()
    for candidate in candidates:
        if candidate not in seen:
            seen.add(candidate)
            result.append(candidate)
    return result


def _system_recipients(approval_ty_code, used_mber_sns=None):
    used = {int(value) for value in (used_mber_sns or []) if value not in (None, "")}
    # The chairman is never reintroduced as a hidden recipient.  With
    # delegation OFF he is already the final approver; with delegation ON he
    # must not exist in any actual role.
    used.add(CHAIRMAN_MBER_SN)
    g.curs.execute(
        """SELECT m.mber_sn,
                  m.mber_nm,
                  m.dept_code,
                  dc.code_nm AS dept_nm,
                  oc.code_nm AS ofcps_nm
             FROM member m
        LEFT JOIN code dc
               ON dc.parnts_code='DEPT_CODE' AND dc.code=m.dept_code
        LEFT JOIN code oc
               ON oc.parnts_code='OFCPS_CODE' AND oc.code=m.ofcps_code
            WHERE m.mber_sttus_code='H'
              AND (m.author_sn=1 OR m.dept_code='CEO' OR m.mber_sn=63)
         ORDER BY m.mber_sn"""
    )
    recipients = []
    for row in g.curs.fetchall(transform=False):
        mber_sn = int(row["mber_sn"])
        if mber_sn in used:
            continue
        item = _normalise_row(row)
        item.update(
            {
                "reg_type": 2,
                "system_at": True,
                "locked_at": True,
                "system": True,
                "locked": True,
            }
        )
        recipients.append(item)
        used.add(mber_sn)

    g.curs.execute(
        """SELECT code_ordr
             FROM code
            WHERE parnts_code='APPROVAL_TY_CODE'
              AND code=%s""",
        approval_ty_code,
    )
    row = g.curs.fetchone()
    if row and int(row["code_ordr"]) in (2, 3) and 91 not in used:
        member = _member_rows([91]).get(91)
        if member and member.get("mber_sttus_code") == "H":
            member.update(
                {
                    "reg_type": 2,
                    "system_at": True,
                    "locked_at": True,
                    "system": True,
                    "locked": True,
                }
            )
            recipients.append(member)
    return recipients


def _legacy_preview(
    approval_ty_code,
    dept_code,
    condition_code,
    include_system_recipients=True,
):
    """Describe the active hard-coded validator without enabling a managed rule.

    The result is only an administration-page starting point.  ``configured``
    stays false, so new documents continue through the existing validator until
    an administrator explicitly saves a versioned rule.
    """
    g.curs.execute(
        """SELECT auth_type, conditions
             FROM approval_auth
            WHERE approval_ty_code=%s""",
        approval_ty_code,
    )
    auth = g.curs.fetchone() or {"auth_type": 1, "conditions": 0}
    auth_type = int(auth.get("auth_type") or 0)
    conditions = int(auth.get("conditions") or 0)
    dept_code = str(dept_code or "").upper()
    condition_code = str(condition_code or DEFAULT_CONDITION).upper()
    execution = []

    def append_member(reg_type, mber_sn):
        execution.append(
            {
                "reg_type": reg_type,
                "sequence_order": len(execution) + 1,
                "recipient_order": None,
                "target_type": "MEMBER",
                "target_mber_sn": int(mber_sn),
                "resolved_mber_sn": int(mber_sn),
                "mber_sn": int(mber_sn),
            }
        )

    if dept_code == "ST":
        append_member(0, 63)
        append_member(1, 91)
        append_member(1, 93)
        append_member(1, CHAIRMAN_MBER_SN)
    else:
        if approval_ty_code in EXPENSE_APPROVAL_TYPES:
            if condition_code in ("EXPENSE_50000_99999", "EXPENSE_GTE_100000"):
                if dept_code.startswith("TS") or dept_code == "CT":
                    append_member(0, 63)
        elif approval_ty_code in TRAVEL_APPROVAL_TYPES:
            append_member(0, 59)
            append_member(0, 19)
            if dept_code.startswith("TS") or dept_code == "CT":
                append_member(0, 63)
        elif dept_code.startswith("TS") or dept_code in ("CT", "SA"):
            append_member(0, 63)

        execution.append(
            {
                "reg_type": 1,
                "sequence_order": len(execution) + 1,
                "recipient_order": None,
                "target_type": "TEAM_LEADER",
                "target_mber_sn": None,
                "resolved_mber_sn": None,
                "mber_sn": None,
                "mber_nm": "작성자 소속 팀장",
            }
        )
        if approval_ty_code in EXPENSE_APPROVAL_TYPES:
            if condition_code in ("EXPENSE_50000_99999", "EXPENSE_GTE_100000"):
                append_member(
                    1,
                    91 if dept_code.startswith("TS") or dept_code == "CT" else 63,
                )
        else:
            append_member(
                1,
                91
                if dept_code.startswith("TS") or dept_code in ("CT", "SA")
                else 63,
            )

        requires_chairman = False
        if conditions and approval_ty_code in LEAVE_APPROVAL_TYPES:
            requires_chairman = condition_code == "LEAVE_NON_MANAGER"
        elif auth_type == 2 and approval_ty_code in EXPENSE_APPROVAL_TYPES:
            requires_chairman = condition_code == "EXPENSE_GTE_100000"
        elif auth_type == 2:
            requires_chairman = True
        if requires_chairman:
            append_member(1, CHAIRMAN_MBER_SN)

    member_map = _member_rows(
        [step["mber_sn"] for step in execution if step.get("mber_sn")]
    )
    for step in execution:
        member = member_map.get(step.get("mber_sn"))
        if member:
            step.update(
                {
                    "mber_nm": member.get("mber_nm"),
                    "dept_nm": member.get("dept_nm"),
                    "ofcps_nm": member.get("ofcps_nm"),
                }
            )
    used = [step["mber_sn"] for step in execution if step.get("mber_sn")]
    return {
        "schema_available": True,
        "configured": False,
        "source": "legacy",
        "rule_sn": None,
        "chairman_delegate_at": CHAIRMAN_MBER_SN not in used,
        "chairman_delegate": CHAIRMAN_MBER_SN not in used,
        "steps": execution,
        "system_recipients": (
            _system_recipients(approval_ty_code, used)
            if include_system_recipients
            else []
        ),
        "legacy_preview": True,
    }


def resolve_rule(
    approval_ty_code,
    dept_code,
    condition_code=DEFAULT_CONDITION,
    include_system_recipients=True,
):
    """Resolve exact/fallback rules without changing legacy behavior when absent."""
    approval_ty_code = _as_int(approval_ty_code, "approval_ty_code")
    dept_code = str(dept_code or "").strip().upper()
    condition_code = str(condition_code or DEFAULT_CONDITION).strip().upper()
    if not schema_available():
        return {
            "schema_available": False,
            "configured": False,
            "source": "legacy",
            "rule_sn": None,
            "chairman_delegate_at": None,
            "steps": [],
            "system_recipients": [],
        }

    for candidate in _candidate_keys(approval_ty_code, dept_code, condition_code):
        g.curs.execute(
            """SELECT k.current_rule_sn
                 FROM approval_line_rule_key k
                WHERE k.approval_ty_code=%s
                  AND k.dept_code=%s
                  AND k.condition_code=%s""",
            candidate,
        )
        head = g.curs.fetchone()
        if not head or not head.get("current_rule_sn"):
            continue
        rule = _load_rule(head["current_rule_sn"], dept_code=dept_code)
        if not rule or rule["inherit_at"]:
            continue
        steps = rule["resolved_steps"]
        used = [step["mber_sn"] for step in steps if step.get("mber_sn")]
        return {
            "schema_available": True,
            "configured": True,
            "source": "exact" if candidate[1] == dept_code else "common",
            "matched_key": {
                "approval_ty_code": candidate[0],
                "dept_code": candidate[1],
                "condition_code": candidate[2],
            },
            "rule_sn": rule["rule_sn"],
            "key_sn": rule["key_sn"],
            "version_no": rule["version_no"],
            "version": rule["version_no"],
            "chairman_delegate_at": rule["chairman_delegate_at"],
            "chairman_delegate": rule["chairman_delegate_at"],
            "steps": steps,
            "system_recipients": _system_recipients(approval_ty_code, used)
            if include_system_recipients
            else [],
        }

    return _legacy_preview(
        approval_ty_code,
        dept_code,
        condition_code,
        include_system_recipients=include_system_recipients,
    )


def _exact_head(approval_ty_code, dept_code, condition_code, lock=False):
    query = """SELECT k.key_sn,
                      k.approval_ty_code,
                      k.dept_code,
                      k.condition_code,
                      k.current_rule_sn,
                      k.lock_version
                 FROM approval_line_rule_key k
                WHERE k.approval_ty_code=%s
                  AND k.dept_code=%s
                  AND k.condition_code=%s"""
    if lock:
        query += " FOR UPDATE"
    g.curs.execute(query, (approval_ty_code, dept_code, condition_code))
    return _normalise_row(g.curs.fetchone(transform=False))


def _history_for_key(key_sn):
    if not key_sn:
        return []
    g.curs.execute(
        """SELECT rule_sn
             FROM approval_line_rule
            WHERE key_sn=%s
         ORDER BY version_no DESC""",
        key_sn,
    )
    return [_load_rule(row["rule_sn"]) for row in g.curs.fetchall()]


def get_rule(params):
    approval_ty_code = _as_int(params.get("approval_ty_code"), "approval_ty_code")
    dept_code = str(params.get("dept_code") or "").strip().upper()
    condition_code = str(params.get("condition_code") or DEFAULT_CONDITION).strip().upper()
    if not dept_code:
        raise ApprovalLineValidationError("부서를 선택해 주세요.")

    if not schema_available():
        resolved = resolve_rule(approval_ty_code, dept_code, condition_code)
        return {
            "schema_available": False,
            "exact_rule": None,
            "rule": None,
            "key": {"key_sn": None, "lock_version": 0},
            "lock_version": 0,
            "history": [],
            "source": resolved["source"],
            "resolved": resolved,
            "preview": resolved,
            "system_recipients": resolved["system_recipients"],
        }

    head = _exact_head(approval_ty_code, dept_code, condition_code)
    exact_rule = _load_rule(head["current_rule_sn"], dept_code) if head and head["current_rule_sn"] else None
    resolved = resolve_rule(approval_ty_code, dept_code, condition_code)
    resolved_rule = None
    if resolved.get("rule_sn"):
        resolved_rule = _load_rule(resolved["rule_sn"], dept_code)
    displayed_rule = exact_rule or resolved_rule
    key = {
        "key_sn": head["key_sn"] if head else None,
        "lock_version": int(head["lock_version"]) if head else 0,
    }
    return {
        "schema_available": True,
        "exact_rule": exact_rule,
        "rule": displayed_rule,
        "key": key,
        "lock_version": key["lock_version"],
        "history": _history_for_key(head["key_sn"]) if head else [],
        "source": resolved["source"],
        "resolved": resolved,
        "preview": resolved,
        "system_recipients": resolved["system_recipients"],
    }


def preview_rule(params):
    approval_ty_code = _as_int(params.get("approval_ty_code"), "approval_ty_code")
    dept_code = str(params.get("preview_dept_code") or params.get("dept_code") or "").strip().upper()
    condition_code = str(params.get("condition_code") or DEFAULT_CONDITION).strip().upper()

    if "steps" not in params:
        resolved = resolve_rule(approval_ty_code, dept_code, condition_code)
    else:
        chairman_delegate_at = _as_bool(
            params.get("chairman_delegate_at"), "chairman_delegate_at"
        )
        steps = _canonical_steps(params.get("steps"), chairman_delegate_at)
        resolved_steps = _decorate_steps(steps, dept_code)
        used = [step["mber_sn"] for step in resolved_steps if step.get("mber_sn")]
        resolved = {
            "schema_available": schema_available(),
            "configured": True,
            "source": "preview",
            "rule_sn": None,
            "chairman_delegate_at": chairman_delegate_at,
            "chairman_delegate": chairman_delegate_at,
            "steps": resolved_steps,
            "system_recipients": _system_recipients(approval_ty_code, used),
        }

    drafter_mber_sn = _as_int(
        params.get("drafter_mber_sn"), "drafter_mber_sn", allow_none=True
    )
    if drafter_mber_sn:
        drafter = _member_rows([drafter_mber_sn]).get(drafter_mber_sn)
        if not drafter or drafter.get("mber_sttus_code") != "H":
            raise ApprovalLineValidationError("작성자 정보가 올바르지 않습니다.")
        if any(step.get("mber_sn") == drafter_mber_sn for step in resolved["steps"]):
            raise ApprovalLineValidationError("작성자는 규칙 단계에 중복 지정할 수 없습니다.")
        drafter_step = dict(drafter)
        drafter_step.update(
            {
                "reg_type": 1,
                "sequence_order": 0,
                "recipient_order": None,
                "target_type": "MEMBER",
                "target_mber_sn": drafter_mber_sn,
                "resolved_mber_sn": drafter_mber_sn,
                "resolved": True,
                "drafter_at": True,
                "locked_at": True,
            }
        )
        resolved["steps"] = [drafter_step] + resolved["steps"]
    return resolved


def _lock_or_create_key(approval_ty_code, dept_code, condition_code, register_id):
    g.curs.execute(
        """INSERT INTO approval_line_rule_key
                  (approval_ty_code, dept_code, condition_code, register_id)
           VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE key_sn=LAST_INSERT_ID(key_sn)""",
        (approval_ty_code, dept_code, condition_code, register_id),
    )
    return _exact_head(approval_ty_code, dept_code, condition_code, lock=True)


def _append_revision(
    approval_ty_code,
    dept_code,
    condition_code,
    expected_lock_version,
    chairman_delegate_at,
    inherit_at,
    change_reason,
    steps,
    register_id,
):
    head = _lock_or_create_key(
        approval_ty_code, dept_code, condition_code, register_id
    )
    current_lock_version = int(head["lock_version"])
    if current_lock_version != expected_lock_version:
        raise ApprovalLineConflictError(
            "다른 관리자가 먼저 결재라인을 변경했습니다. 새로고침 후 다시 시도해 주세요.",
            {
                "expected_lock_version": expected_lock_version,
                "current_lock_version": current_lock_version,
            },
        )

    g.curs.execute(
        "SELECT IFNULL(MAX(version_no), 0) + 1 AS next_version FROM approval_line_rule WHERE key_sn=%s",
        head["key_sn"],
    )
    version_no = int(g.curs.fetchone()["next_version"])
    g.curs.execute(
        """INSERT INTO approval_line_rule
                  (key_sn, version_no, chairman_delegate_at, inherit_at,
                   change_reason, register_id)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            head["key_sn"],
            version_no,
            1 if chairman_delegate_at else 0,
            1 if inherit_at else 0,
            change_reason,
            register_id,
        ),
    )
    rule_sn = g.curs.lastrowid
    if not inherit_at and steps:
        rows = []
        for step in steps:
            rows.append(
                (
                    rule_sn,
                    step["reg_type"],
                    step["sequence_order"],
                    step["recipient_order"],
                    step["target_type"],
                    step["target_mber_sn"],
                )
            )
        g.curs.executemany(
            """INSERT INTO approval_line_rule_step
                      (rule_sn, reg_type, sequence_order, recipient_order,
                       target_type, target_mber_sn)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            rows,
        )

    g.curs.execute(
        """UPDATE approval_line_rule_key
              SET current_rule_sn=%s,
                  lock_version=lock_version+1,
                  update_dtm=NOW(),
                  updater_id=%s
            WHERE key_sn=%s
              AND lock_version=%s""",
        (rule_sn, register_id, head["key_sn"], expected_lock_version),
    )
    if g.curs.cursor.rowcount != 1:
        raise ApprovalLineConflictError(
            "결재라인 저장 중 버전 충돌이 발생했습니다. 새로고침 후 다시 시도해 주세요."
        )
    return rule_sn


def save_rule(params, register_id):
    if not schema_available():
        raise ApprovalLineSchemaUnavailableError(
            "결재라인 규칙 DB 마이그레이션이 적용되지 않았습니다."
        )
    approval_ty_code, dept_code, condition_code = _validate_key(
        params.get("approval_ty_code"),
        params.get("dept_code"),
        params.get("condition_code", DEFAULT_CONDITION),
    )
    chairman_delegate_at = _as_bool(
        params.get("chairman_delegate_at"), "chairman_delegate_at"
    )
    change_reason = str(params.get("change_reason") or "").strip()
    if not change_reason:
        raise ApprovalLineValidationError("변경사유를 입력해 주세요.")
    if len(change_reason) > 500:
        raise ApprovalLineValidationError("변경사유는 500자 이내로 입력해 주세요.")
    lock_version = _as_int(params.get("lock_version", 0), "lock_version")
    steps = _canonical_steps(params.get("steps"), chairman_delegate_at)

    # For a concrete department, detect TEAM_LEADER/member collisions before save.
    if dept_code != COMMON_DEPT_CODE:
        _decorate_steps(steps, dept_code)
    rule_sn = _append_revision(
        approval_ty_code,
        dept_code,
        condition_code,
        lock_version,
        chairman_delegate_at,
        False,
        change_reason,
        steps,
        str(register_id),
    )
    result = get_rule(
        {
            "approval_ty_code": approval_ty_code,
            "dept_code": dept_code,
            "condition_code": condition_code,
        }
    )
    result.update({"status": True, "saved_rule_sn": rule_sn})
    return result


def reset_override(params, register_id):
    if not schema_available():
        raise ApprovalLineSchemaUnavailableError(
            "결재라인 규칙 DB 마이그레이션이 적용되지 않았습니다."
        )
    approval_ty_code, dept_code, condition_code = _validate_key(
        params.get("approval_ty_code"),
        params.get("dept_code"),
        params.get("condition_code", DEFAULT_CONDITION),
    )
    if dept_code == COMMON_DEPT_CODE:
        raise ApprovalLineValidationError("공통 규칙은 상속 상태로 되돌릴 수 없습니다.")
    reason = str(params.get("change_reason") or "").strip()
    if not reason:
        raise ApprovalLineValidationError("변경사유를 입력해 주세요.")
    lock_version = _as_int(params.get("lock_version", 0), "lock_version")
    current = _exact_head(approval_ty_code, dept_code, condition_code)
    chairman_delegate_at = True
    if current and current.get("current_rule_sn"):
        current_rule = _load_rule(current["current_rule_sn"], dept_code)
        chairman_delegate_at = current_rule["chairman_delegate_at"]

    rule_sn = _append_revision(
        approval_ty_code,
        dept_code,
        condition_code,
        lock_version,
        chairman_delegate_at,
        True,
        reason,
        [],
        str(register_id),
    )
    result = get_rule(
        {
            "approval_ty_code": approval_ty_code,
            "dept_code": dept_code,
            "condition_code": condition_code,
        }
    )
    result.update({"status": True, "saved_rule_sn": rule_sn})
    return result


def restore_rule(params, register_id):
    if not schema_available():
        raise ApprovalLineSchemaUnavailableError(
            "결재라인 규칙 DB 마이그레이션이 적용되지 않았습니다."
        )
    source_rule_sn = _as_int(
        params.get("restore_rule_sn", params.get("source_rule_sn", params.get("rule_sn"))),
        "restore_rule_sn",
    )
    source = _load_rule(source_rule_sn)
    if not source:
        raise ApprovalLineValidationError("복원할 버전을 찾을 수 없습니다.")
    approval_ty_code, dept_code, condition_code = _validate_key(
        params.get("approval_ty_code", source["approval_ty_code"]),
        params.get("dept_code", source["dept_code"]),
        params.get("condition_code", source["condition_code"]),
    )
    source = _load_rule(source_rule_sn, dept_code)
    if not source or not (
        int(source["approval_ty_code"]) == approval_ty_code
        and source["dept_code"] == dept_code
        and source["condition_code"] == condition_code
    ):
        raise ApprovalLineValidationError("복원할 버전이 현재 규칙의 이력이 아닙니다.")
    reason = str(params.get("change_reason") or "").strip()
    if not reason:
        raise ApprovalLineValidationError("변경사유를 입력해 주세요.")
    lock_version = _as_int(params.get("lock_version", 0), "lock_version")
    steps = [] if source["inherit_at"] else _canonical_steps(
        source["steps"], source["chairman_delegate_at"]
    )
    rule_sn = _append_revision(
        approval_ty_code,
        dept_code,
        condition_code,
        lock_version,
        source["chairman_delegate_at"],
        source["inherit_at"],
        reason,
        steps,
        str(register_id),
    )
    result = get_rule(
        {
            "approval_ty_code": approval_ty_code,
            "dept_code": dept_code,
            "condition_code": condition_code,
        }
    )
    result.update({"status": True, "saved_rule_sn": rule_sn})
    return result


def build_approval_line(
    approval_ty_code,
    dept_code,
    drafter_mber_sn,
    condition_code=DEFAULT_CONDITION,
    requested_approval_list=None,
):
    """Build the immutable line snapshot for a newly-created approval.

    Returns ``configured=False`` when callers must use the legacy validator.
    The returned ``approval_list`` is ready for ``insert_approval_member``;
    system recipients are included once and marked only in the response copy.
    """
    resolved = resolve_rule(
        approval_ty_code,
        dept_code,
        condition_code,
        include_system_recipients=True,
    )
    if not resolved["configured"]:
        return resolved

    drafter_mber_sn = _as_int(drafter_mber_sn, "drafter_mber_sn")
    if any(step.get("mber_sn") == drafter_mber_sn for step in resolved["steps"]):
        raise ApprovalLineValidationError("작성자는 규칙 단계에 중복 지정할 수 없습니다.")

    required_execution = [
        {
            "mber_sn": step["mber_sn"],
            "reg_type": step["reg_type"],
            "locked_at": True,
        }
        for step in resolved["steps"]
        if int(step["reg_type"]) in (0, 1)
    ]
    required_recipients = [
        {
            "mber_sn": step["mber_sn"],
            "reg_type": 2,
            "locked_at": True,
        }
        for step in resolved["steps"]
        if int(step["reg_type"]) == 2
    ]

    used = {drafter_mber_sn}
    used.update(int(item["mber_sn"]) for item in required_execution)
    used.update(int(item["mber_sn"]) for item in required_recipients)
    system_recipient_sns = {
        int(item["mber_sn"]) for item in resolved["system_recipients"]
    }
    optional_cooperators = []
    optional_recipients = []
    requested_members = []
    for item in requested_approval_list or []:
        if not isinstance(item, dict):
            raise ApprovalLineValidationError("선택 결재라인 형식이 올바르지 않습니다.")
        reg_type = _as_int(item.get("reg_type"), "reg_type")
        # Mandatory approvers are server-owned.  A client-supplied approver is
        # ignored so it can never weaken or reorder the configured rule.
        if reg_type == 1:
            continue
        if reg_type not in (0, 2):
            raise ApprovalLineValidationError("선택 단계는 협조 또는 수신만 가능합니다.")
        mber_sn = _as_int(
            item.get("mber_sn", item.get("target_mber_sn")), "mber_sn"
        )
        if mber_sn == CHAIRMAN_MBER_SN:
            raise ApprovalLineValidationError(
                "회장은 규칙의 마지막 실제 결재자로만 지정할 수 있습니다."
            )
        # An immutable system receiver wins over a client-selected role.
        if mber_sn in used or mber_sn in system_recipient_sns:
            continue
        used.add(mber_sn)
        requested_members.append(mber_sn)
        target = {"mber_sn": mber_sn, "reg_type": reg_type, "locked_at": False}
        if reg_type == 0:
            optional_cooperators.append(target)
        else:
            optional_recipients.append(target)

    active_requested = _member_rows(requested_members)
    inactive_requested = [
        mber_sn
        for mber_sn in requested_members
        if not active_requested.get(mber_sn)
        or active_requested[mber_sn].get("mber_sttus_code") != "H"
    ]
    if inactive_requested:
        raise ApprovalLineValidationError(
            "선택 결재라인에 퇴사자 또는 존재하지 않는 직원이 포함되어 있습니다.",
            {"mber_sns": inactive_requested},
        )

    if resolved["chairman_delegate_at"]:
        final_execution = required_execution + optional_cooperators
    else:
        # Rule validation guarantees the final required item is chairman.
        final_execution = (
            required_execution[:-1]
            + optional_cooperators
            + required_execution[-1:]
        )

    approval_list = [
        {"mber_sn": drafter_mber_sn, "reg_type": 1, "locked_at": True}
    ]
    approval_list.extend(final_execution)
    approval_list.extend(required_recipients)
    approval_list.extend(optional_recipients)
    approval_list.extend(
        {
            "mber_sn": recipient["mber_sn"],
            "reg_type": 2,
            "locked_at": True,
            "system_at": True,
        }
        for recipient in resolved["system_recipients"]
        if int(recipient["mber_sn"]) not in used
    )
    result = dict(resolved)
    result["approval_list"] = approval_list
    return result


def update_approval_snapshot(approval_sn, resolved):
    """Attach the selected rule revision to a newly inserted approval row."""
    if not resolved or not resolved.get("configured"):
        return 0
    if not schema_available():
        return 0
    g.curs.execute(
        """UPDATE approval
              SET approval_line_rule_sn=%s,
                  chairman_delegate_at=%s
            WHERE approval_sn=%s
              AND approval_line_rule_sn IS NULL
              AND chairman_delegate_at IS NULL""",
        (
            resolved["rule_sn"],
            1 if resolved["chairman_delegate_at"] else 0,
            _as_int(approval_sn, "approval_sn"),
        ),
    )
    return g.curs.cursor.rowcount
