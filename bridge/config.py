import os
from pathlib import Path

APP_NAME = "agentbridge-1c"
VERSION = "1.0.0"


def _env(name, default=""):
    return (os.environ.get(name) or default).strip()


class Config:
    def __init__(self):
        base = _env("ONEC_BASE_URL")
        self.onec_base_url = (base.rstrip("/") + "/") if base else ""
        self.onec_token = _env("ONEC_TOKEN")
        try:
            self.onec_timeout = float(_env("ONEC_TIMEOUT", "15") or 15)
        except ValueError:
            self.onec_timeout = 15.0
        self.license_key = _env("AGENTBRIDGE_LICENSE_KEY")
        public_key = _env("AGENTBRIDGE_PUBLIC_KEY")
        self.public_key_path = Path(public_key) if public_key else Path(__file__).resolve().parent / "public_key.json"
        state_dir = _env("AGENTBRIDGE_STATE_DIR")
        self.state_dir = Path(state_dir) if state_dir else Path.home() / ".agentbridge"
        self.gateway_token = _env("AGENTBRIDGE_GATEWAY_TOKEN")
        try:
            self.port = int(_env("PORT", "8080") or 8080)
        except ValueError:
            self.port = 8080
