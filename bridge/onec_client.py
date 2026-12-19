import json
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from .config import VERSION
except ImportError:
    from config import VERSION


class OneCError(Exception):
    pass


class OneCClient:
    def __init__(self, base_url: str, token: str, timeout: float = 15.0):
        if not base_url:
            raise OneCError("Не задан ONEC_BASE_URL — укажите адрес HTTP-сервиса 1С, например http://1c-server/base/hs/agentbridge/")
        self.base_url = base_url.rstrip("/") + "/"
        self.token = token or ""
        self.timeout = timeout

    def get(self, resource: str, params: dict = None) -> dict:
        clean = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        query = ("?" + urllib.parse.urlencode(clean)) if clean else ""
        url = self.base_url + resource + query
        headers = {
            "X-Bridge-Token": self.token,
            "Accept": "application/json",
            "User-Agent": f"agentbridge-1c/{VERSION}",
        }
        last_error = None
        for attempt in range(2):
            request = urllib.request.Request(url, method="GET", headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read().decode("utf-8", "replace")
                data = json.loads(raw) if raw.strip() else {}
                if isinstance(data, dict) and data.get("error"):
                    raise OneCError(f"1С вернула ошибку: {data['error']}")
                return data
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")[:300]
                if exc.code == 401:
                    raise OneCError("1С отклонила токен доступа (HTTP 401). Проверьте ONEC_TOKEN и токен в модуле HTTP-сервиса 1С.")
                last_error = OneCError(f"1С вернула HTTP {exc.code}: {body}")
                if exc.code < 500:
                    break
            except urllib.error.URLError as exc:
                last_error = OneCError(f"Нет связи с 1С по адресу {self.base_url}: {exc.reason}")
            except json.JSONDecodeError:
                last_error = OneCError("1С вернула не JSON. Проверьте, что HTTP-сервис опубликован и возвращает application/json.")
            except TimeoutError:
                last_error = OneCError("1С не ответила вовремя. Увеличьте ONEC_TIMEOUT или проверьте сервер 1С.")
            if attempt == 0:
                time.sleep(0.3)
        raise last_error or OneCError("Не удалось выполнить запрос к 1С")
