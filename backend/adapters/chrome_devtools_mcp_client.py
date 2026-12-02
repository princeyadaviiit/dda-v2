"""Chrome DevTools MCP adapter for browser inspection, diagnostics, and page data access."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.config import Settings
from backend.models import MCPServerStatus, utc_iso
from .mcp_stdio_client import PersistentMCPClient


class ChromeDevToolsMCPClient:
    """Bridges to chrome-devtools-mcp connected to the local loopback Chrome CDP session."""

    def __init__(self, settings: Settings):
        self.settings = settings
        cdm_cfg = settings.runtime_cfg.get("chrome_devtools_mcp", {})
        self.enabled = bool(cdm_cfg.get("enabled", True))
        self.timeout_seconds = float(cdm_cfg.get("timeout_seconds", 20))

        js_entry = next((a for a in settings.chrome_devtools_args if a.endswith(".js")), "")
        self.configured = self.enabled and bool(js_entry) and Path(js_entry).exists()
        self._client = PersistentMCPClient(
            name="chrome-devtools",
            command=settings.chrome_devtools_command,
            args=settings.chrome_devtools_args,
            timeout_seconds=self.timeout_seconds,
        )
        self._last_status = MCPServerStatus(
            name="chrome-devtools",
            configured=self.configured,
            connected=False,
            status="DISCONNECTED" if self.configured else "UNCONFIGURED",
            command=f"{settings.chrome_devtools_command} {' '.join(settings.chrome_devtools_args)}",
        )
        self._last_diagnostics: dict[str, Any] = {}

    async def probe(self) -> MCPServerStatus:
        """Verify tool discovery and list open Chrome pages via Chrome DevTools MCP."""
        if not self.configured:
            self._last_status = MCPServerStatus(
                name="chrome-devtools",
                configured=False,
                connected=False,
                status="UNCONFIGURED",
                last_error="chrome-devtools-mcp binary not found on disk.",
                command=f"{self.settings.chrome_devtools_command} {' '.join(self.settings.chrome_devtools_args)}",
            )
            return self._last_status

        tools: list[str] = []
        connected = False
        status = "DISCONNECTED"
        last_error: str | None = None

        try:
            tools = await self._client.list_tools()
            pages_res = await self._client.call_tool("list_pages", {})
            text = str(pages_res.get("text", ""))
            if pages_res.get("success") and "Could not connect to Chrome" not in text:
                connected = True
                status = "CONNECTED"
                self._last_diagnostics = {
                    **self._last_diagnostics,
                    "success": True,
                    "pages": text,
                    "checked_at_utc": utc_iso(),
                }
            else:
                status = "DEGRADED" if tools else "DISCONNECTED"
                last_error = text or "list_pages failed"
        except Exception as exc:
            last_error = str(exc)
            status = "DISCONNECTED"

        self._last_status = MCPServerStatus(
            name="chrome-devtools",
            configured=True,
            connected=connected,
            status=status,  # type: ignore[arg-type]
            tool_count=len(tools),
            tools=tools,
            last_checked_utc=utc_iso(),
            last_error=last_error,
            command=f"{self.settings.chrome_devtools_command} {' '.join(self.settings.chrome_devtools_args)}",
        )
        return self._last_status

    async def inspect_browser(self) -> dict[str, Any]:
        """Run lightweight browser diagnostics via Chrome DevTools MCP."""
        if not self.configured:
            return {"success": False, "error": "chrome-devtools-mcp unconfigured"}
        try:
            import re
            pages = await self._client.call_tool("list_pages", {})
            pages_text = str(pages.get("text", ""))
            m_tv = re.search(r"(\d+):[^\n]*tradingview\.com", pages_text, re.IGNORECASE)
            m_any = re.search(r"(\d+):", pages_text)
            page_id = int(m_tv.group(1)) if m_tv else (int(m_any.group(1)) if m_any else None)
            console_args = {"pageId": page_id} if page_id is not None else {}
            console = await self._client.call_tool("list_console_messages", console_args)
            self._last_diagnostics = {
                "success": True,
                "pages": pages_text,
                "console_preview": str(console.get("text", ""))[:1000],
                "checked_at_utc": utc_iso(),
            }
            return self._last_diagnostics
        except Exception as exc:
            return {"success": False, "error": str(exc), "checked_at_utc": utc_iso()}

    def get_cached_status(self) -> MCPServerStatus:
        return self._last_status

    def get_last_diagnostics(self) -> dict[str, Any]:
        return self._last_diagnostics

    async def close(self) -> None:
        await self._client.close()
