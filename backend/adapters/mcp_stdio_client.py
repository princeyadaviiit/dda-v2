"""Persistent stdio MCP client built on official mcp SDK with single-owner task and backoff."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@dataclass
class _MCPRequest:
    kind: str  # "list_tools" | "call_tool"
    tool_name: str | None
    arguments: dict[str, Any] | None
    future: asyncio.Future[Any]


class PersistentMCPClient:
    """Manages a persistent stdio MCP session in a dedicated owner task."""

    def __init__(
        self,
        name: str,
        command: str,
        args: list[str],
        env: dict[str, str] | None = None,
        timeout_seconds: float = 25.0,
    ):
        self.name = name
        self.command = command
        self.args = args
        self.env = env
        self.timeout_seconds = timeout_seconds

        self._queue: asyncio.Queue[_MCPRequest | None] = asyncio.Queue()
        self._owner_task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()
        self._connected = False
        self._cached_tools: list[str] = []
        self._last_error: str | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def cached_tools(self) -> list[str]:
        return list(self._cached_tools)

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def _ensure_started(self) -> None:
        if self._owner_task is None or self._owner_task.done():
            self._owner_task = asyncio.create_task(self._run_owner(), name=f"mcp-owner-{self.name}")

    async def _run_owner(self) -> None:
        backoff = 1.0
        while True:
            params = StdioServerParameters(command=self.command, args=self.args, env=self.env)
            try:
                async with stdio_client(params) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await asyncio.wait_for(session.initialize(), timeout=self.timeout_seconds)
                        tools_resp = await asyncio.wait_for(session.list_tools(), timeout=self.timeout_seconds)
                        self._cached_tools = [t.name for t in tools_resp.tools]
                        self._connected = True
                        self._last_error = None
                        backoff = 1.0

                        while True:
                            req = await self._queue.get()
                            if req is None:
                                self._connected = False
                                return
                            try:
                                if req.kind == "list_tools":
                                    resp = await asyncio.wait_for(session.list_tools(), timeout=self.timeout_seconds)
                                    names = [t.name for t in resp.tools]
                                    self._cached_tools = names
                                    if not req.future.done():
                                        req.future.set_result(names)
                                elif req.kind == "call_tool":
                                    resp = await asyncio.wait_for(
                                        session.call_tool(req.tool_name or "", req.arguments or {}),
                                        timeout=self.timeout_seconds,
                                    )
                                    parsed = self._parse_tool_response(resp)
                                    if not req.future.done():
                                        req.future.set_result(parsed)
                            except Exception as exc:
                                self._last_error = str(exc)
                                if not req.future.done():
                                    req.future.set_exception(exc)
                                # If transport/timeout broke session, break to reconnect
                                if isinstance(exc, (TimeoutError, BrokenPipeError, EOFError, OSError)):
                                    break
            except asyncio.CancelledError:
                self._connected = False
                return
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)
                # Fail any pending queued items immediately rather than hanging callers
                while not self._queue.empty():
                    pending = self._queue.get_nowait()
                    if pending is None:
                        return
                    if not pending.future.done():
                        pending.future.set_exception(RuntimeError(f"MCP {self.name} connection error: {exc}"))
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2.0, 30.0)

    @staticmethod
    def _parse_tool_response(resp: Any) -> dict[str, Any]:
        texts: list[str] = []
        for block in getattr(resp, "content", []) or []:
            txt = getattr(block, "text", None)
            if txt is not None:
                texts.append(txt)
        combined = "\n".join(texts).strip()
        is_error = bool(getattr(resp, "isError", False))

        if combined:
            try:
                data = json.loads(combined)
                if isinstance(data, dict):
                    if is_error and "success" not in data:
                        data["success"] = False
                    return data
                return {"success": not is_error, "data": data}
            except json.JSONDecodeError:
                return {"success": not is_error, "text": combined}
        return {"success": not is_error}

    async def list_tools(self) -> list[str]:
        async with self._lock:
            self._ensure_started()
            loop = asyncio.get_running_loop()
            fut: asyncio.Future[Any] = loop.create_future()
            await self._queue.put(_MCPRequest(kind="list_tools", tool_name=None, arguments=None, future=fut))
            return await asyncio.wait_for(fut, timeout=self.timeout_seconds + 5.0)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        async with self._lock:
            self._ensure_started()
            loop = asyncio.get_running_loop()
            fut: asyncio.Future[Any] = loop.create_future()
            await self._queue.put(
                _MCPRequest(kind="call_tool", tool_name=tool_name, arguments=arguments or {}, future=fut)
            )
            return await asyncio.wait_for(fut, timeout=self.timeout_seconds + 5.0)

    async def close(self) -> None:
        if self._owner_task and not self._owner_task.done():
            await self._queue.put(None)
            try:
                await asyncio.wait_for(self._owner_task, timeout=5.0)
            except Exception:
                self._owner_task.cancel()
        self._connected = False
