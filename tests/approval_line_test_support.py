from dataclasses import dataclass


@dataclass
class ExpectedQuery:
    needle: str
    rows: list


class _RawCursorState:
    def __init__(self):
        self.rowcount = 0


class ScriptedCursor:
    """Small cursor double that verifies SQL calls in their execution order."""

    def __init__(self, expectations=()):
        self.expectations = list(expectations)
        self.current_rows = []
        self.calls = []
        self.cursor = _RawCursorState()
        self.lastrowid = 0

    def execute(self, query, params=()):
        normalized = " ".join(query.split())
        self.calls.append((normalized, params))
        if not self.expectations:
            raise AssertionError("Unexpected SQL: {} params={!r}".format(normalized, params))
        expected = self.expectations.pop(0)
        if expected.needle not in normalized:
            raise AssertionError(
                "Expected SQL containing {!r}, got {!r}".format(
                    expected.needle, normalized
                )
            )
        self.current_rows = [dict(row) for row in expected.rows]
        self.cursor.rowcount = len(self.current_rows)
        return self.cursor.rowcount

    def executemany(self, query, params=()):
        params = list(params)
        self.calls.append((" ".join(query.split()), params))
        self.cursor.rowcount = len(params)
        return self.cursor.rowcount

    def fetchone(self, transform=True):
        if not self.current_rows:
            return None
        return dict(self.current_rows.pop(0))

    def fetchall(self, transform=True):
        rows = [dict(row) for row in self.current_rows]
        self.current_rows = []
        return rows

    def assert_exhausted(self):
        if self.expectations:
            raise AssertionError(
                "Expected SQL was not executed: {}".format(
                    [item.needle for item in self.expectations]
                )
            )


def expected(needle, *rows):
    return ExpectedQuery(needle=needle, rows=list(rows))


def active_member(mber_sn, name=None, dept_code="TS1"):
    return {
        "mber_sn": int(mber_sn),
        "mber_nm": name or "member-{}".format(mber_sn),
        "dept_code": dept_code,
        "dept_nm": dept_code,
        "ofcps_nm": "직원",
        "mber_sttus_code": "H",
    }
