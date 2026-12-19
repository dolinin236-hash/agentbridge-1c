import datetime as dt
import json
import re
import time

try:
    from .config import Config
    from .license import PLAN_TITLES, check_license
    from .onec_client import OneCClient, OneCError
    from .store import UsageStore
except ImportError:
    from config import Config
    from license import PLAN_TITLES, check_license
    from onec_client import OneCClient, OneCError
    from store import UsageStore

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

TOOL_NAMES = (
    "counterparties_search",
    "stock_balance",
    "sales_summary",
    "documents_list",
    "debts_summary",
)


def _annotations(title: str) -> dict:
    return {
        "title": title,
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }


def tools_spec() -> list:
    return [
        {
            "name": "counterparties_search",
            "title": "Поиск контрагентов",
            "description": "Поиск контрагентов в 1С по части наименования или ИНН. Только чтение. Возвращает JSON: items[{id, name, inn, kpp}], count.",
            "annotations": _annotations("Поиск контрагентов в 1С"),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Часть наименования или ИНН; пустая строка — первые записи по алфавиту"},
                    "limit": {"type": "integer", "description": "Сколько записей вернуть, от 1 до 50", "minimum": 1, "maximum": 50},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "stock_balance",
            "title": "Остатки на складах",
            "description": "Остатки товаров на складах из 1С. Только чтение. Возвращает JSON: items[{nomenclature, warehouse, quantity}], count.",
            "annotations": _annotations("Остатки товаров на складах 1С"),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Часть названия номенклатуры; пустая строка — любые товары"},
                    "warehouse": {"type": "string", "description": "Часть названия склада; пустая строка — все склады"},
                    "limit": {"type": "integer", "description": "Сколько записей вернуть, от 1 до 50", "minimum": 1, "maximum": 50},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "sales_summary",
            "title": "Сводка продаж",
            "description": "Сводка продаж за период по документам реализации: сумма, количество документов, топ контрагентов. Только чтение.",
            "annotations": _annotations("Сводка продаж за период"),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "date_from": {"type": "string", "description": "Начало периода в формате ГГГГ-ММ-ДД; по умолчанию 30 дней назад"},
                    "date_to": {"type": "string", "description": "Конец периода в формате ГГГГ-ММ-ДД; по умолчанию сегодня"},
                    "top": {"type": "integer", "description": "Сколько контрагентов в топе, от 1 до 20", "minimum": 1, "maximum": 20},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "documents_list",
            "title": "Документы реализации",
            "description": "Список документов реализации за период: номер, дата, контрагент, сумма, проведён ли. Только чтение.",
            "annotations": _annotations("Документы реализации за период"),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "date_from": {"type": "string", "description": "Начало периода в формате ГГГГ-ММ-ДД; по умолчанию 30 дней назад"},
                    "date_to": {"type": "string", "description": "Конец периода в формате ГГГГ-ММ-ДД; по умолчанию сегодня"},
                    "counterparty": {"type": "string", "description": "Часть названия контрагента; пустая строка — все"},
                    "limit": {"type": "integer", "description": "Сколько документов вернуть, от 1 до 50", "minimum": 1, "maximum": 50},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "debts_summary",
            "title": "Задолженность контрагентов",
            "description": "Задолженность контрагентов по данным бухгалтерского учёта (сальдо расчётов с покупателями и поставщиками). Только чтение.",
            "annotations": _annotations("Задолженность контрагентов по данным 1С"),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Сколько контрагентов вернуть, от 1 до 50", "minimum": 1, "maximum": 50},
                },
                "additionalProperties": False,
            },
        },
    ]


def _text(args: dict, key: str, max_len: int = 120) -> str:
    value = args.get(key)
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)):
        return ""
    return str(value).strip()[:max_len]


def _limit(args: dict, default: int, maximum: int) -> int:
    raw = args.get("limit", args.get("top", default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default
    return max(1, min(maximum, value))


def _period(args: dict, default_days: int = 30):
    today = dt.date.today()
    default_from = (today - dt.timedelta(days=default_days)).isoformat()
    default_to = today.isoformat()
    date_from = _text(args, "date_from", 10)
    date_to = _text(args, "date_to", 10)
    if not DATE_RE.match(date_from):
        date_from = default_from
    if not DATE_RE.match(date_to):
        date_to = default_to
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    return date_from, date_to


class Dispatcher:
    def __init__(self, config: Config = None):
        self.config = config or Config()
        self.license = check_license(self.config.license_key, self.config.public_key_path)
        self.store = UsageStore(self.config.state_dir)
        self._client = None

    def _client_instance(self) -> OneCClient:
        if self._client is None:
            self._client = OneCClient(self.config.onec_base_url, self.config.onec_token, self.config.onec_timeout)
        return self._client

    @staticmethod
    def _text_result(text: str, is_error: bool = False) -> dict:
        return {"content": [{"type": "text", "text": text}], "isError": bool(is_error)}

    @staticmethod
    def _short_args(args: dict) -> str:
        try:
            return json.dumps(args, ensure_ascii=False)[:300]
        except Exception:
            return ""

    def handle(self, message: dict):
        method = message.get("method")
        req_id = message.get("id")
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        if method == "initialize":
            result = {
                "protocolVersion": params.get("protocolVersion") or "2025-03-26",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "agentbridge-1c", "version": "1.0.0"},
                "instructions": "Инструменты AgentBridge дают ИИ-агенту доступ только для чтения к данным 1С: контрагенты, остатки, продажи, реализации, задолженность. База не изменяется.",
            }
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_spec()}}
        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}
        if method == "resources/templates/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": []}}
        if method == "prompts/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}
        if method == "tools/call":
            return {"jsonrpc": "2.0", "id": req_id, "result": self._call_tool(params)}
        if isinstance(method, str) and method.startswith("notifications/"):
            return None
        if req_id is None:
            return None
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Метод не поддерживается: {method}"}}

    def _call_tool(self, params: dict) -> dict:
        name = params.get("name")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        if name not in TOOL_NAMES:
            return self._text_result(json.dumps({"error": f"Неизвестный инструмент: {name}"}, ensure_ascii=False), True)
        allowed, used = self.store.try_consume(self.license.monthly_limit)
        started = time.time()
        if not allowed:
            self.store.audit({"tool": name, "status": "limit", "used": used})
            message = (
                f"Достигнут месячный лимит тарифа «{PLAN_TITLES[self.license.plan]}»: "
                f"{self.license.monthly_limit} вызовов. Оформите тариф выше или дождитесь следующего месяца."
            )
            return self._text_result(json.dumps({"error": message}, ensure_ascii=False), True)
        try:
            data = self._do_call(name, args)
            self.store.audit(
                {
                    "tool": name,
                    "args": self._short_args(args),
                    "status": "ok",
                    "ms": int((time.time() - started) * 1000),
                    "used": used,
                }
            )
            return self._text_result(json.dumps(data, ensure_ascii=False))
        except OneCError as exc:
            self.store.audit({"tool": name, "args": self._short_args(args), "status": "onec_error", "error": str(exc)})
            return self._text_result(json.dumps({"error": str(exc)}, ensure_ascii=False), True)
        except Exception as exc:
            self.store.audit({"tool": name, "status": "error", "error": repr(exc)[:300]})
            return self._text_result(json.dumps({"error": f"Внутренняя ошибка: {exc}"}, ensure_ascii=False), True)

    def _do_call(self, name: str, args: dict):
        client = self._client_instance()
        if name == "counterparties_search":
            return client.get("counterparties", {"query": _text(args, "query"), "limit": _limit(args, 20, 50)})
        if name == "stock_balance":
            return client.get(
                "stock",
                {
                    "query": _text(args, "query"),
                    "warehouse": _text(args, "warehouse"),
                    "limit": _limit(args, 30, 50),
                },
            )
        if name == "sales_summary":
            date_from, date_to = _period(args)
            return client.get("sales", {"from": date_from, "to": date_to, "top": _limit(args, 5, 20)})
        if name == "documents_list":
            date_from, date_to = _period(args)
            return client.get(
                "documents",
                {
                    "from": date_from,
                    "to": date_to,
                    "counterparty": _text(args, "counterparty"),
                    "limit": _limit(args, 20, 50),
                },
            )
        if name == "debts_summary":
            return client.get("debts", {"limit": _limit(args, 20, 50)})
        raise OneCError("Инструмент не реализован")
