"""One command that verifies everything: tests, type check, build, end-to-end check and browser pass.

It starts its own backend (throwaway database, port 8001) and preview server (port 4173), and stops
them afterwards, so your own data and dev servers are not touched.
Usage (from backend/):  .venv\\Scripts\\python.exe scripts\\verify_all.py
Results: backend/.logs/verify/summary.txt plus one log per step.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"
LOGS = BACKEND / ".logs" / "verify"
NPM = "npm.cmd" if os.name == "nt" else "npm"
PY = sys.executable
summary: list[str] = []


def note(line: str) -> None:
    summary.append(line)
    print(line, flush=True)
    (LOGS / "summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")


def step(name: str, cmd: list[str], cwd: Path, env: dict | None = None) -> None:
    log = LOGS / f"{name}.log"
    with log.open("w", encoding="utf-8") as out:
        try:
            code = subprocess.run(cmd, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, timeout=600).returncode
        except subprocess.TimeoutExpired:
            code = "TIMEOUT"
    note(f"{name}: exit {code}")


def wait_for(url: str) -> bool:
    for _ in range(90):
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except OSError:
            time.sleep(1)
    return False


def stop(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    step("pytest", [PY, "-m", "pytest", "-W", "error::ResourceWarning"], BACKEND, env)
    step("vitest", [NPM, "test"], FRONTEND, env)
    step("typecheck", [NPM, "run", "typecheck"], FRONTEND, env)
    step("build", [NPM, "run", "build"], FRONTEND, env)

    (BACKEND / ".logs" / "verify.db").unlink(missing_ok=True)
    servers = []
    with (LOGS / "server-api.log").open("w") as api_log, (LOGS / "server-web.log").open("w") as web_log:
        try:
            servers.append(subprocess.Popen(
                [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8001"], cwd=BACKEND,
                env={**env, "DATABASE_URL": "sqlite:///./.logs/verify.db"}, stdout=api_log, stderr=subprocess.STDOUT))
            servers.append(subprocess.Popen(
                [NPM, "run", "preview", "--", "--host", "127.0.0.1", "--port", "4173", "--strictPort"], cwd=FRONTEND,
                env={**env, "VITE_PROXY_TARGET": "http://127.0.0.1:8001"}, stdout=web_log, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL))
            if wait_for("http://127.0.0.1:4173/api/v1/health") and all(p.poll() is None for p in servers):
                e2e_env = {**env, "E2E_FRONT": "http://127.0.0.1:4173", "E2E_BACK": "http://127.0.0.1:8001"}
                step("e2e", [PY, "scripts/e2e_smoke.py"], BACKEND, e2e_env)
                step("browser", [PY, "scripts/screenshots.py"], BACKEND, env)
            else:
                note("servers: FAILED to start (are ports 8001/4173 already in use?)")
        finally:
            for p in servers:
                stop(p)
    note("FINISHED")
    return 0 if all("exit 0" in s for s in summary[:-1]) else 1


if __name__ == "__main__":
    sys.exit(main())
