"""Cliente HTTP educado: identifica o projeto, respeita limites e tenta de novo em falhas temporárias."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from radar.config import RAW_DIR, USER_AGENT


class HttpClient:
    def __init__(self, delay: float = 0.6, timeout: int = 30, headers: dict | None = None):
        self.delay = delay
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})})
        retry = Retry(total=4, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET",), respect_retry_after_header=True)
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self._last = 0.0

    def get_json(self, url: str, params: dict | None = None) -> Any:
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        resp = self.session.get(url, params=params, timeout=self.timeout)
        self._last = time.monotonic()
        resp.raise_for_status()
        return resp.json()

    def get_text(self, url: str, params: dict | None = None) -> str:
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        resp = self.session.get(url, params=params, timeout=self.timeout)
        self._last = time.monotonic()
        resp.raise_for_status()
        resp.encoding = resp.encoding or "utf-8"
        return resp.text


def save_raw(source: str, payload: Any) -> Path:
    """Guarda a resposta bruta da coleta (útil para auditoria e reprocessamento)."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    folder = RAW_DIR / source
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stamp}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path
