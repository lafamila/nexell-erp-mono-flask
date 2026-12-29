import datetime
import re

from flask import session
from pytz import timezone


MAX_MONTHLY_VALUE = 2147483647


def get_monthly_edit_date():
    return datetime.datetime.now(timezone('Asia/Seoul')).date()


def get_monthly_edit_target_date(target_date=None):
    target_date = target_date or get_monthly_edit_date()
    return target_date.replace(day=1) - datetime.timedelta(days=1)


def get_monthly_edit_window(target_date=None):
    target_date = target_date or get_monthly_edit_date()
    first_weekday = target_date.replace(day=1)
    while first_weekday.weekday() >= 5:
        first_weekday += datetime.timedelta(days=1)
    return first_weekday, first_weekday + datetime.timedelta(days=6)


def is_monthly_edit_window(target_date=None):
    target_date = target_date or get_monthly_edit_date()
    start_date, end_date = get_monthly_edit_window(target_date)
    return start_date <= target_date <= end_date


def is_first_weekday(target_date=None):
    """Backward-compatible alias for the monthly edit permission window."""
    return is_monthly_edit_window(target_date)


def has_monthly_edit_access(member_sn):
    member = session.get("member")
    if not member:
        return False
    try:
        return int(member["auth_cd"]) == 1 or int(member["member_sn"]) == member_sn
    except (KeyError, TypeError, ValueError):
        return False


def parse_monthly_value(value):
    normalized = str(value or "").replace(",", "").strip()
    if re.fullmatch(r"[0-9]+", normalized) is None:
        raise ValueError("올바른 형식이 아닙니다.")
    number = int(normalized)
    if number > MAX_MONTHLY_VALUE:
        raise ValueError("올바른 형식이 아닙니다.")
    return number
