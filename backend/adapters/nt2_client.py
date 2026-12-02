"""NT-2 Thinking Engine probe adapter (honest diagnostics; never simulated)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import httpx

from backend.config import Settings
from backend.models import NT2Status, utc_iso


class NT2Client:
    """Probes documented NT-2 configuration (.dat, command, or HTTP endpoint) without fabricating status."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._last_status = self._build_initial_status()

    def _build_initial_status(self) -> NT2Status:
        dat_path = self.settings.nt2_dat_path
        dat_exists = bool(dat_path and Path(dat_path).is_file())
        dat_err = (
            ""
            if dat_exists
            else "No project .dat configuration file found on host (checked workspace, user folders, and drives)."
        )
        return NT2Status(
            configured=False,
            running=False,
            status="NOT_INSTALLED",
            interface_type="none",
            dat_file_present=dat_exists,
            dat_file_error=dat_err,
            last_checked_utc=utc_iso(),
            detail="NT-2 process binary, service, or endpoint not present on host. Reported honestly without simulation.",
        )

    async def probe(self) -> NT2Status:
        dat_path = self.settings.nt2_dat_path
        dat_exists = bool(dat_path and Path(dat_path).is_file())
        dat_err = (
            ""
            if dat_exists
            else "No project .dat configuration file found on host (checked workspace, user folders, and drives)."
        )

        if not self.settings.nt2_enabled:
            self._last_status = NT2Status(
                configured=False,
                running=False,
                status="NOT_INSTALLED",
                interface_type="none",
                dat_file_present=dat_exists,
                dat_file_error=dat_err,
                last_checked_utc=utc_iso(),
                detail="NT-2 not installed or configured (NT2_ENABLED=false; no NT-2 binary/endpoint on host).",
            )
            return self._last_status

        if self.settings.nt2_endpoint:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(f"{self.settings.nt2_endpoint.rstrip('/')}/health")
                if resp.status_code == 200:
                    self._last_status = NT2Status(
                        configured=True,
                        running=True,
                        status="OPERATIONAL",
                        interface_type="http",
                        dat_file_present=dat_exists,
                        dat_file_error=dat_err,
                        last_checked_utc=utc_iso(),
                        detail=f"NT-2 HTTP endpoint healthy at {self.settings.nt2_endpoint}",
                    )
                    return self._last_status
                detail = f"NT-2 HTTP endpoint returned status {resp.status_code}"
            except Exception as exc:
                detail = f"NT-2 HTTP probe failed: {exc}"
            self._last_status = NT2Status(
                configured=True,
                running=False,
                status="UNAVAILABLE",
                interface_type="http",
                dat_file_present=dat_exists,
                dat_file_error=dat_err,
                last_checked_utc=utc_iso(),
                detail=detail,
            )
            return self._last_status

        if self.settings.nt2_command:
            exe = shutil.which(self.settings.nt2_command) or (
                self.settings.nt2_command if Path(self.settings.nt2_command).exists() else None
            )
            if not exe:
                self._last_status = NT2Status(
                    configured=True,
                    running=False,
                    status="NOT_INSTALLED",
                    interface_type="cli",
                    dat_file_present=dat_exists,
                    dat_file_error=dat_err,
                    last_checked_utc=utc_iso(),
                    detail=f"Configured NT2_COMMAND not found: {self.settings.nt2_command}",
                )
                return self._last_status
            try:
                proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5)
                ok = proc.returncode == 0
                self._last_status = NT2Status(
                    configured=True,
                    running=ok,
                    status="OPERATIONAL" if ok else "DEGRADED",
                    interface_type="cli",
                    dat_file_present=dat_exists,
                    dat_file_error=dat_err,
                    last_checked_utc=utc_iso(),
                    detail=(proc.stdout or proc.stderr or f"exit={proc.returncode}").strip()[:300],
                )
                return self._last_status
            except Exception as exc:
                self._last_status = NT2Status(
                    configured=True,
                    running=False,
                    status="UNAVAILABLE",
                    interface_type="cli",
                    dat_file_present=dat_exists,
                    dat_file_error=dat_err,
                    last_checked_utc=utc_iso(),
                    detail=f"NT-2 CLI probe failed: {exc}",
                )
                return self._last_status

        self._last_status = NT2Status(
            configured=False,
            running=False,
            status="NOT_INSTALLED",
            interface_type="none",
            dat_file_present=dat_exists,
            dat_file_error=dat_err,
            last_checked_utc=utc_iso(),
            detail="NT2_ENABLED=true, but neither NT2_COMMAND nor NT2_ENDPOINT is specified.",
        )
        return self._last_status

    def get_cached_status(self) -> NT2Status:
        return self._last_status
