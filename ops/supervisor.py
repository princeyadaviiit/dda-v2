"""Single-instance supervisor monitoring backend health without restarting healthy services."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCK_FILE = PROJECT_ROOT / "scratch" / "supervisor.pid"


def _backend_healthy(url: str = "http://127.0.0.1:8000/api/health") -> bool:
    try:
        r = httpx.get(url, timeout=4.0)
        return r.status_code == 200
    except Exception:
        return False


def main() -> None:
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.exists():
        old_pid = LOCK_FILE.read_text(encoding="utf-8").strip()
        if old_pid.isdigit():
            # Verify whether process is still alive on Windows
            chk = subprocess.run(["tasklist", "/FI", f"PID eq {old_pid}"], capture_output=True, text=True)
            if old_pid in chk.stdout:
                print(f"Supervisor already running under PID {old_pid}; exiting to avoid duplicate loops.")
                return

    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    proc: subprocess.Popen[bytes] | None = None
    backoff = 5

    try:
        while True:
            if _backend_healthy():
                backoff = 5
                time.sleep(30)
                continue

            if proc is not None and proc.poll() is None:
                # Process exists and is starting up
                time.sleep(10)
                continue

            print("Backend not responding; starting uvicorn backend.main:app...")
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=str(PROJECT_ROOT),
            )
            time.sleep(backoff)
            backoff = min(backoff * 2, 120)
    except KeyboardInterrupt:
        if proc and proc.poll() is None:
            proc.terminate()
    finally:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
