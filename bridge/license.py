import datetime as _dt
import json
from dataclasses import dataclass

try:
    from . import crypto
except ImportError:
    import crypto

PLAN_LIMITS = {"free": 200, "pro": 20000, "business": 1000000}
PLAN_TITLES = {"free": "Старт (пробный)", "pro": "Бизнес", "business": "Компания"}


@dataclass
class LicenseState:
    plan: str
    org: str = ""
    expires: str = ""
    valid: bool = False
    message: str = ""

    @property
    def monthly_limit(self) -> int:
        return PLAN_LIMITS.get(self.plan, PLAN_LIMITS["free"])


def add_months(date: _dt.date, months: int) -> _dt.date:
    total = date.month - 1 + months
    year = date.year + total // 12
    month = total % 12 + 1
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    days = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return _dt.date(year, month, min(date.day, days[month - 1]))


def issue_token(payload: dict, private_key: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = crypto.sign(data, private_key)
    return "AB1." + crypto.b64e(data) + "." + crypto.b64e(signature)


def verify_token(token: str, public_key: dict):
    if not token:
        return None
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != "AB1":
        return None
    try:
        data = crypto.b64d(parts[1])
        signature = crypto.b64d(parts[2])
    except Exception:
        return None
    if not crypto.verify(data, signature, public_key):
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _bundled_public_key():
    try:
        from .default_public_key import PUBLIC_KEY
        return PUBLIC_KEY
    except Exception:
        pass
    try:
        from default_public_key import PUBLIC_KEY
        return PUBLIC_KEY
    except Exception:
        return None


def load_public_key(path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        data = _bundled_public_key()
        if not data:
            raise
    if "public" in data:
        data = data["public"]
    return {"n": data["n"], "e": int(data["e"])}


def check_license(token: str, public_key_path) -> LicenseState:
    if not token:
        return LicenseState(plan="free", message="Ключ не задан — пробный режим «Старт»: 200 вызовов в месяц.")
    try:
        public_key = load_public_key(public_key_path)
    except Exception:
        return LicenseState(plan="free", message="Не найден публичный ключ лицензии — включён пробный режим.")
    payload = verify_token(token, public_key)
    if payload is None:
        return LicenseState(plan="free", message="Ключ лицензии недействителен — включён пробный режим.")
    plan = str(payload.get("p", "free"))
    if plan not in ("pro", "business"):
        return LicenseState(plan="free", message="Неизвестный тариф в ключе — включён пробный режим.")
    expires = str(payload.get("e", ""))
    if not expires or expires < _dt.date.today().isoformat():
        return LicenseState(
            plan="free",
            org=str(payload.get("o", "")),
            expires=expires,
            message=f"Срок действия ключа истёк ({expires}) — включён пробный режим.",
        )
    return LicenseState(
        plan=plan,
        org=str(payload.get("o", "")),
        expires=expires,
        valid=True,
        message=f"Тариф «{PLAN_TITLES[plan]}» активен до {expires}.",
    )
