"""Zero-dependency Keenable 1.0 REST client (Search, Live Fetch+Schema, Cloud Monitors v2, Billing)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


KEENABLE_BASE = "https://api.keenable.ai"


class KeenableError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"Keenable HTTP {status}: {message}")
        self.status = status
        self.message = message


class KeenableClient:
    def __init__(self, api_key: str | None = None, timeout: int = 20):
        self.api_key = (api_key or os.environ.get("KEENABLE_API_KEY", "")).strip()
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise KeenableError(401, "KEENABLE_API_KEY is not configured")
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"{KEENABLE_BASE}{path}",
            data=data,
            method=method,
            headers={
                "X-API-Key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "MuseDealRadar/2.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")[:500]
            raise KeenableError(int(e.code), err_body) from e
        except Exception as e:
            raise KeenableError(0, str(e)) from e

    def search(
        self,
        query: str,
        *,
        mode: str = "pro",
        max_results: int = 8,
        query_time: str | None = "7d",
        objective: str | None = None,
        snippet_max_length: int = 320,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "query": query,
            "mode": mode,
            "max_results": max_results,
            "snippet_max_length": snippet_max_length,
            "disable_cards": True,
        }
        if query_time:
            payload["query_time"] = query_time
        if objective:
            payload["objective"] = objective
        res = self._request("POST", "/v1/search", payload)
        return res.get("results") or []

    def fetch(
        self,
        urls: list[str],
        *,
        prompt: str | None = None,
        schema: dict[str, Any] | None = None,
        max_chars: int = 2500,
        max_age_hours: int = 0,
    ) -> list[dict[str, Any]]:
        content_cfg: dict[str, Any] = {"max_chars": max_chars}
        if prompt:
            content_cfg["prompt"] = prompt
        if schema:
            content_cfg["schema"] = schema
        payload: dict[str, Any] = {
            "urls": urls[:20],
            "content": content_cfg,
            "retrieval": {"max_age_hours": max_age_hours},
        }
        res = self._request("POST", "/v1/fetch", payload)
        return res.get("results") or []

    def get_billing(self) -> dict[str, Any]:
        return self._request("GET", "/v1/billing")

    # --- Keenable Cloud Monitors v2 (FREE cloud cron, survives VM sleep!) ---

    def list_monitors(self) -> list[dict[str, Any]]:
        res = self._request("GET", "/v1/monitors")
        return res.get("data") or res.get("monitors") or []

    def create_monitor(
        self,
        *,
        name: str,
        query: str,
        cron_expr: str = "0 */2 * * *",
        timezone: str = "Asia/Shanghai",
    ) -> dict[str, Any]:
        payload = {
            "name": name,
            "search": {"query": query},
            "schedule": {"type": "cron", "value": cron_expr, "timezone": timezone},
        }
        return self._request("POST", "/v1/monitors", payload)

    def get_monitor_results(self, monitor_id: str, min_importance: int = 3) -> list[dict[str, Any]]:
        res = self._request("GET", f"/v1/monitors/{monitor_id}/results?min_importance={min_importance}")
        return res.get("data") or res.get("results") or []

    def trigger_monitor(self, monitor_id: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/monitors/{monitor_id}/trigger", {})

    def delete_monitor(self, monitor_id: str) -> dict[str, Any]:
        return self._request("DELETE", f"/v1/monitors/{monitor_id}")
