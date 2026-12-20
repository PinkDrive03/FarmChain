r"""Keep the API/MySQL local and reconnect the Vercel frontend without exposing DB ports.

Usage: backend\.venv\Scripts\python.exe scripts\vercel-local.py start|deploy|recover|status|stop
The private tunnel key and process logs live in LOCALAPPDATA, never in this repository.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

if sys.stdout is not None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr is not None:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = Path(os.environ["LOCALAPPDATA"]) / "FarmChain" / "vercel-link"
STATE_FILE = STATE_DIR / "runtime.json"
PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
CLOUDFLARED = STATE_DIR.parent / "tools" / "cloudflared.exe"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SCOPE = "ngchieu"


def save(state):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = STATE_FILE.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(temporary, STATE_FILE)


@contextmanager
def exclusive_lock(name, wait=0):
    """OS releases locks on exit/crash; stale lock files do not block recovery."""
    import msvcrt
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with (STATE_DIR / f"{name}.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        deadline = time.monotonic() + wait
        acquired = False
        try:
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    acquired = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(0.2)
            yield acquired
        finally:
            if acquired:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def read_state():
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}


def owned_pid(pid, name):
    if not pid:
        return False
    marker = {"api": "app.main:app", "gateway": "app.local_gateway:app", "tunnel": "cloudflared", "watch": "vercel-local.py watch"}[name]
    shell = shutil.which("pwsh") or "powershell.exe"
    script = f"[Console]::OutputEncoding=[Text.UTF8Encoding]::new(); (Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"
    result = subprocess.run([shell, "-NoProfile", "-Command", script], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=HIDDEN)
    command = unicodedata.normalize("NFC", result.stdout).lower()
    executable = unicodedata.normalize("NFC", str(CLOUDFLARED if name == "tunnel" else PYTHON)).lower()
    if name == "watch":
        # Absolute script paths are normally quoted by Windows subprocess.
        pythonw = unicodedata.normalize("NFC", str(PYTHON.with_name("pythonw.exe"))).lower()
        return (executable in command or pythonw in command) and "vercel-local.py" in command and re.search(r'\bwatch(?:\s|$)', command) is not None
    return marker in command and executable in command


def stop_one(state, name):
    pid = state.get("pids", {}).get(name)
    if owned_pid(pid, name):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=HIDDEN)
    state.setdefault("pids", {}).pop(name, None)


def free_port(port):
    for _ in range(20):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return
        time.sleep(0.25)
    raise RuntimeError(f"Port {port} is already in use. Stop only the FarmChain link process before restarting.")


def launch(state, name, command, env):
    with (STATE_DIR / f"{name}.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=HIDDEN)
    state.setdefault("pids", {})[name] = process.pid
    save(state)


def wait_url(url, headers=None):
    for _ in range(80):
        try:
            result = httpx.get(url, headers=headers, timeout=3)
            if result.status_code == 200:
                return result
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Could not start {url}. Check local logs in {STATE_DIR}.")


def tunnel_healthy(state):
    if not state.get("tunnelUrl"):
        return False
    return service_healthy(state["tunnelUrl"] + "/api/health", {"x-farmchain-proxy-key": state.get("proxySecret", "")})


def service_healthy(url, headers=None):
    try:
        result = httpx.get(url, headers=headers, timeout=5)
        return result.status_code == 200 and result.json().get("status") == "ok"
    except (httpx.HTTPError, ValueError):
        return False


def start_api(state):
    stop_one(state, "api")
    free_port(8011)
    env = os.environ.copy()
    frontend = state.get("frontendUrl", "https://farmchain.invalid")
    origins = [frontend, "https://farmchain-ngchieu.vercel.app"]
    if state.get("deploymentUrl"):
        origins.append(state["deploymentUrl"])
    env.update({"FARMCHAIN_ENV": "production", "FARMCHAIN_DEMO_MODE": "true", "FARMCHAIN_PUBLIC_DEMO_LOGIN": "true", "FARMCHAIN_AUTO_MIGRATE": "false", "FARMCHAIN_FRONTEND_ORIGIN": ",".join(dict.fromkeys(origins)), "FARMCHAIN_PUBLIC_BASE_URL": frontend, "FARMCHAIN_MAX_UPLOAD_MB": "4", "FARMCHAIN_FILE_STORAGE": "database"})
    launch(state, "api", [str(PYTHON), "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "8011", "--no-proxy-headers"], env)
    wait_url("http://127.0.0.1:8011/api/health")


def start(frontend=None):
    import secrets
    state = read_state()
    state["enabled"] = True
    if frontend:
        parsed = urlparse(frontend)
        if parsed.scheme != "https" or not parsed.hostname or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username:
            raise RuntimeError("Use the HTTPS origin of the Vercel frontend, without a path or query.")
        if frontend.rstrip("/") != state.get("frontendUrl"):
            state["frontendUrl"] = frontend.rstrip("/")
            stop_one(state, "api")
    state.setdefault("proxySecret", secrets.token_hex(32))
    save(state)
    if not owned_pid(state.get("pids", {}).get("api"), "api") or not service_healthy("http://127.0.0.1:8011/api/health"):
        start_api(state)
    if not owned_pid(state.get("pids", {}).get("gateway"), "gateway") or not service_healthy("http://127.0.0.1:8010/api/health", {"x-farmchain-proxy-key": state["proxySecret"]}):
        stop_one(state, "gateway")
        free_port(8010)
        env = os.environ.copy()
        env.update({"FARMCHAIN_PROXY_SECRET": state["proxySecret"], "FARMCHAIN_LOCAL_BACKEND": "http://127.0.0.1:8011"})
        launch(state, "gateway", [str(PYTHON), "-m", "uvicorn", "app.local_gateway:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "8010", "--no-proxy-headers"], env)
        wait_url("http://127.0.0.1:8010/api/health", {"x-farmchain-proxy-key": state["proxySecret"]})
    tunnel_running = owned_pid(state.get("pids", {}).get("tunnel"), "tunnel")
    if tunnel_running and not tunnel_healthy(state) and not tunnel_healthy(state):
        print("Previous tunnel is unreachable. Reconnecting the local API...", flush=True)
        stop_one(state, "tunnel")
        tunnel_running = False
    if not tunnel_running:
        if not CLOUDFLARED.exists():
            raise RuntimeError(f"Install the official cloudflared binary at {CLOUDFLARED}.")
        state.pop("tunnelUrl", None)
        launch(state, "tunnel", [str(CLOUDFLARED), "tunnel", "--url", "http://127.0.0.1:8010", "--no-autoupdate"], os.environ.copy())
        for _ in range(100):
            log = (STATE_DIR / "tunnel.log").read_text(encoding="utf-8", errors="replace")
            match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log)
            if match:
                state["tunnelUrl"] = match.group(0)
                break
            time.sleep(0.5)
        if not state.get("tunnelUrl"):
            raise RuntimeError("Tunnel did not return an HTTPS address. Check tunnel.log.")
    save(state)
    health = wait_url(state["tunnelUrl"] + "/api/health", {"x-farmchain-proxy-key": state["proxySecret"]}).json()
    if httpx.get(state["tunnelUrl"] + "/api/health", timeout=20).status_code != 403:
        raise RuntimeError("Tunnel gate failed its access check. Deployment stopped.")
    print(f"Local API online; database={health['database']}; protected HTTPS tunnel ready.")
    return state


def cli(*args, value=None):
    pnpm = shutil.which("pnpm") or str(Path(os.environ["USERPROFILE"]) / ".cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm.cmd")
    command = [pnpm, "dlx", "vercel@68.2.0", *args, "--scope", SCOPE]
    env = os.environ.copy()
    # Task Scheduler does not inherit Codex's Node/Pnpm PATH additions. Pnpm's
    # bundled launcher locates Node itself, but child CLI shims also need it.
    bundled_node = Path(os.environ["USERPROFILE"]) / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin"
    if (bundled_node / "node.exe").exists():
        env["PATH"] = str(bundled_node) + os.pathsep + str(Path(pnpm).parent) + os.pathsep + env.get("PATH", "")
    if value is None:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=HIDDEN)
        lines = []
        for line in process.stdout:
            print(line, end="", flush=True)
            lines.append(line)
        code = process.wait()
        output = "".join(lines)
    else:
        result = subprocess.run(command, cwd=ROOT, env=env, input=value, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=HIDDEN)
        output = (result.stdout + result.stderr).replace(value.strip(), "[redacted]")
        print(output.strip(), flush=True)
        code = result.returncode
    if code:
        raise RuntimeError("Vercel command failed; see the output above. Local data was not moved.")
    return output


def deploy(frontend=None, *, reuse_release=False):
    state = start(frontend)
    if not (ROOT / ".vercel/project.json").exists():
        raise RuntimeError("First run: pnpm dlx vercel@68.2.0 link --yes --scope ngchieu --project farmchain")
    for name, value, kind in [("FARMCHAIN_BACKEND_URL", state["tunnelUrl"], "--no-sensitive"), ("FARMCHAIN_PROXY_SECRET", state["proxySecret"], "--sensitive"), ("NEXT_PUBLIC_FARMCHAIN_DEMO_LOGIN", "true", "--no-sensitive")]:
        cli("env", "add", name, "--environment", "production", "--force", "--yes", kind, value=value + "\n")
    # Upload only the frontend; .vercelignore excludes the API, .env files and local DB.
    if reuse_release:
        # A connection repair must never publish unrelated working-tree edits.
        release = state.get("frontendUrl") or state.get("deploymentUrl")
        if not release:
            raise RuntimeError("Deploy the frontend once before enabling automatic recovery.")
        print("Reconnecting the existing Vercel release with the new tunnel...", flush=True)
        output = cli("redeploy", release, "--environment", "production", "--json")
    else:
        print("Building and deploying the current local frontend to Vercel...", flush=True)
        output = cli("deploy", "--prod", "--yes")
    clean = re.sub(r"\x1b\[[0-9;]*m", "", output)
    deployment = re.search(r"\bProduction\s*:?\s*(https://[^\s]+)", clean)
    if deployment:
        state["deploymentUrl"] = deployment.group(1).rstrip("/")
    # CLI redeploy --json returns the new deployment URL as structured output.
    if reuse_release:
        for offset, character in enumerate(clean):
            if character != "{":
                continue
            try:
                payload, _ = json.JSONDecoder().raw_decode(clean[offset:])
            except ValueError:
                continue
            metadata = payload.get("deployment", payload) if isinstance(payload, dict) else {}
            if metadata.get("url"):
                state["deploymentUrl"] = "https://" + metadata["url"].removeprefix("https://")
                break
    alias = re.search(r"Aliased\s*:?\s*(https://[^\s]+)", clean)
    if alias:
        url = alias.group(1).rstrip("/")
        state["frontendUrl"] = url
        save(state)
    elif not state.get("frontendUrl"):
        raise RuntimeError("Deployment completed, but its production alias could not be read. Run start --frontend-url <production URL>.")
    if not reuse_release:
        start_api(state)
    state["deployedTunnelUrl"] = state["tunnelUrl"]
    save(state)
    result = wait_url(state["frontendUrl"] + "/backend/api/health").json()
    if result.get("status") != "ok":
        raise RuntimeError("Hosted frontend has not reached the local database.")
    print(f"READY: {state['frontendUrl']} → local API → {result['database']}")


def ensure_watch(state):
    if not owned_pid(state.get("pids", {}).get("watch"), "watch"):
        launch(state, "watch", [str(PYTHON), "-u", str(Path(__file__).resolve()), "watch"], os.environ.copy())


def recover():
    state = start()
    if state.get("tunnelUrl") != state.get("deployedTunnelUrl"):
        deploy(reuse_release=True)
    else:
        wait_url(state["frontendUrl"] + "/backend/api/health")


def watch_tick(failures):
    """Called with the operation lock held; never writes business/database data."""
    state = read_state()
    online = bool(state.get("frontendUrl")) and state.get("tunnelUrl") == state.get("deployedTunnelUrl") and service_healthy(state["frontendUrl"] + "/backend/api/health")
    state["monitor"] = {**state.get("monitor", {}), "checkedAt": datetime.now(timezone.utc).isoformat(), "status": "online" if online else "unreachable"}
    save(state)
    if online:
        return 0
    failures += 1
    if failures >= 3:
        print("Connection failed three health checks; repairing...", flush=True)
        recover()
        state = read_state()
        state["monitor"] = {"checkedAt": datetime.now(timezone.utc).isoformat(), "recoveredAt": datetime.now(timezone.utc).isoformat(), "status": "online"}
        save(state)
        return 0
    return failures


def watch():
    with exclusive_lock("watch") as acquired:
        if not acquired:
            return  # Only one monitor may run, even if two start commands race.
        # The first check must repair immediately after logon/reboot. Waiting for
        # three failed checks leaves every login broken for at least 90 seconds.
        failures, retry_delay = 2, 0
        while True:
            time.sleep(retry_delay)
            try:
                with exclusive_lock("operation") as available:
                    if available:
                        state = read_state()
                        if state.get("enabled") is False:
                            return
                        state.setdefault("pids", {})["watch"] = os.getpid()
                        save(state)
                        failures = watch_tick(failures)
                        retry_delay = 30
                    else:
                        retry_delay = 5
            except (RuntimeError, httpx.HTTPError, OSError, ValueError) as error:
                print(f"Recovery failed ({type(error).__name__}); retrying after backoff. See local service logs.", flush=True)
                failures = 2
                retry_delay = min(max(retry_delay * 2, 30), 300)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["start", "deploy", "recover", "status", "stop", "watch"])
    parser.add_argument("--frontend-url")
    args = parser.parse_args()
    if args.command == "watch":
        # pythonw (Windows logon task) has no console streams. Keep diagnostics
        # outside the repository and append across restarts.
        if sys.stdout is None or sys.stderr is None:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            log = (STATE_DIR / "watch.log").open("a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = log
        watch()
        return
    if args.command == "status":
        state = read_state()
        healthy = tunnel_healthy(state) and state.get("tunnelUrl") == state.get("deployedTunnelUrl") and service_healthy(state.get("frontendUrl", "") + "/backend/api/health")
        print(json.dumps({"frontendUrl": state.get("frontendUrl"), "processes": {name: owned_pid(state.get("pids", {}).get(name), name) for name in ["api", "gateway", "tunnel", "watch"]}, "connectionReady": healthy, "needsDeploy": not healthy, "monitor": state.get("monitor"), "logs": str(STATE_DIR)}, indent=2))
        return
    if args.command == "stop":
        # Stop the supervisor before waiting for an in-progress repair lock.
        stop_one(read_state(), "watch")
    with exclusive_lock("operation", wait=15) as acquired:
        if not acquired:
            raise RuntimeError("A FarmChain connection/deployment operation is already running. Check status and try again later.")
        if args.command == "deploy":
            deploy(args.frontend_url)
        elif args.command == "recover":
            recover()
        elif args.command == "start":
            state = start(args.frontend_url)
            if state.get("deployedTunnelUrl") != state["tunnelUrl"]:
                print("Tunnel address changed. The monitor will reconnect the existing Vercel release; use recover to do so immediately.")
        elif args.command == "stop":
            state = read_state()
            for name in ["watch", "tunnel", "gateway", "api"]:
                stop_one(state, name)
            state["monitor"] = {"status": "stopped"}
            state["enabled"] = False
            save(state)
            print("Stopped only the FarmChain Vercel link. Original local development servers and MySQL were left running.")
            return
        ensure_watch(read_state())


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, httpx.HTTPError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
