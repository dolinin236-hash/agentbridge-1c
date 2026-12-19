import json
import threading
import time
from pathlib import Path


class UsageStore:
    def __init__(self, state_dir):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._usage_path = self.state_dir / "usage.json"
        self._audit_path = self.state_dir / "audit.jsonl"
        self._lock = threading.Lock()

    @staticmethod
    def current_month() -> str:
        return time.strftime("%Y-%m")

    def _read(self) -> dict:
        try:
            with open(self._usage_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            data = {}
        if data.get("month") != self.current_month():
            data = {"month": self.current_month(), "calls": 0}
        return data

    def _write(self, data: dict) -> None:
        tmp = self._usage_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        tmp.replace(self._usage_path)

    def used(self) -> int:
        with self._lock:
            return int(self._read().get("calls", 0))

    def try_consume(self, limit: int):
        with self._lock:
            data = self._read()
            used = int(data.get("calls", 0))
            if used >= limit:
                return False, used
            used += 1
            data["calls"] = used
            self._write(data)
            return True, used

    def audit(self, event: dict) -> None:
        event = dict(event)
        event.setdefault("ts", time.strftime("%Y-%m-%dT%H:%M:%S"))
        with self._lock:
            with open(self._audit_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, ensure_ascii=False) + "\n")
