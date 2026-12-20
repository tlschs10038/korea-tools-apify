"""Minimal JSON-RPC 2.0 client for the Korea Tools MCP server.

The Actor calls the live, verified Korea Tools MCP endpoint
(https://korea-tools.tlschs10038.workers.dev/mcp), which is our own asset.
No third-party website is scraped and no API key is needed.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_ENDPOINT = "https://korea-tools.tlschs10038.workers.dev/mcp"
USER_AGENT = "apify-actor-korea-tools/0.1 (+https://github.com/tlschs10038/korea-tools)"


class KoreaToolsError(RuntimeError):
    """Raised when the Korea Tools MCP endpoint cannot be reached or returns an error."""


def _content_text(result: dict[str, Any]) -> str | None:
    """Return the concatenated text items of an MCP tool result, if any."""
    content = result.get("content")
    if not isinstance(content, list):
        return None
    parts = [
        item.get("text", "")
        for item in content
        if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str)
    ]
    if not parts:
        return None
    return "".join(parts)


def _parse_response(raw: str, content_type: str, request_id: Any) -> dict[str, Any]:
    """Parse a JSON-RPC response that is either plain JSON or a text/event-stream body."""
    text = raw.strip()
    is_sse = "text/event-stream" in content_type.lower() or text.startswith(("event:", "data:"))
    if not is_sse:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise KoreaToolsError(f"Korea Tools endpoint returned non-JSON body: {text[:200]!r}") from exc
        if not isinstance(parsed, dict):
            raise KoreaToolsError("Korea Tools endpoint returned an unexpected JSON body.")
        return parsed

    messages: list[dict[str, Any]] = []
    data_lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
        elif not line.strip() and data_lines:
            payload = "\n".join(data_lines)
            data_lines = []
            try:
                message = json.loads(payload)
            except json.JSONDecodeError:
                continue
            if isinstance(message, dict):
                messages.append(message)
    if data_lines:
        try:
            message = json.loads("\n".join(data_lines))
            if isinstance(message, dict):
                messages.append(message)
        except json.JSONDecodeError:
            pass
    if not messages:
        raise KoreaToolsError(f"Korea Tools endpoint returned an empty event stream: {text[:200]!r}")
    for message in messages:
        if message.get("id") == request_id:
            return message
    return messages[-1]


class KoreaToolsClient:
    """Calls tools on the Korea Tools MCP server over Streamable HTTP (stateless)."""

    def __init__(
        self,
        endpoint: str | None = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
        backoff_s: float = 0.8,
    ) -> None:
        self.endpoint = (endpoint or DEFAULT_ENDPOINT).strip()
        self.timeout_s = float(timeout_s)
        self.max_retries = max(0, int(max_retries))
        self.backoff_s = float(backoff_s)
        self._next_id = 0

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call one MCP tool and return its structured result as a dict."""
        self._next_id += 1
        request_id = self._next_id
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
        response = self._post(payload, request_id)

        error = response.get("error")
        if error is not None:
            message = error.get("message", error) if isinstance(error, dict) else error
            raise KoreaToolsError(f"MCP tool '{name}' returned an error: {message}")

        result = response.get("result")
        if not isinstance(result, dict):
            raise KoreaToolsError(f"MCP tool '{name}' returned no result object.")

        if result.get("isError"):
            detail = _content_text(result) or "unknown tool error"
            raise KoreaToolsError(f"MCP tool '{name}' reported an error: {detail[:300]}")

        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            return structured

        text = _content_text(result)
        if text is None:
            raise KoreaToolsError(f"MCP tool '{name}' returned no content.")
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise KoreaToolsError(f"MCP tool '{name}' returned non-JSON text: {text[:200]!r}") from exc
        if not isinstance(parsed, dict):
            raise KoreaToolsError(f"MCP tool '{name}' returned JSON that is not an object.")
        return parsed

    def _post(self, payload: dict[str, Any], request_id: Any) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": USER_AGENT,
        }
        last_error: KoreaToolsError | None = None
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(self.endpoint, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    raw = response.read().decode("utf-8", errors="replace")
                    content_type = response.headers.get("Content-Type", "")
                    return _parse_response(raw, content_type, request_id)
            except urllib.error.HTTPError as exc:
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="replace")[:200]
                except Exception:  # noqa: BLE001 - best effort detail only
                    pass
                message = f"Korea Tools endpoint returned HTTP {exc.code}: {detail or exc.reason}"
                if exc.code >= 500 or exc.code == 429:
                    last_error = KoreaToolsError(message)
                else:
                    raise KoreaToolsError(message) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = KoreaToolsError(f"Korea Tools endpoint request failed: {exc}")
            if attempt < self.max_retries:
                time.sleep(self.backoff_s * (2**attempt))
        assert last_error is not None
        raise last_error
