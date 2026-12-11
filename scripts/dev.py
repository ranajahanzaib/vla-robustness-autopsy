from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"


def available_port(start: int) -> int:
    for port in range(start, start + 40):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"No available port in range {start}-{start + 39}.")


def stop(process: subprocess.Popen[bytes] | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.send_signal(signal.SIGTERM)
    try:
        process.wait(timeout=5)
    except KeyboardInterrupt:
        process.kill()
        process.wait()
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main() -> int:
    api_port = available_port(int(os.environ.get("AUTOPSY_API_PORT", "3101")))
    api_url = f"http://127.0.0.1:{api_port}"
    api = subprocess.Popen(
        ["uv", "run", "vla-autopsy", "serve", "--host", "127.0.0.1", "--port", str(api_port)],
        cwd=ROOT,
    )
    web_env = os.environ.copy()
    web_env["AUTOPSY_API_URL"] = api_url
    web_env["WATCHPACK_POLLING"] = "1000"
    web_port = available_port(int(os.environ.get("PORT", "3000")))
    web_env["PORT"] = str(web_port)
    next_bin = WEB / "node_modules" / "next" / "dist" / "bin" / "next"
    if not next_bin.exists():
        next_bin = ROOT / "node_modules" / "next" / "dist" / "bin" / "next"

    web: subprocess.Popen[bytes] | None = None
    opener = build_opener(ProxyHandler({}))
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if api.poll() is not None:
                raise RuntimeError("The local API process exited before becoming ready.")
            try:
                with opener.open(f"{api_url}/api/v1/health", timeout=0.5):
                    break
            except (OSError, URLError):
                time.sleep(0.15)
        else:
            raise RuntimeError("The local API did not become ready within 15 seconds.")

        web = subprocess.Popen(
            ["node", str(next_bin), "dev", "--webpack", "--hostname", "127.0.0.1"],
            cwd=WEB,
            env=web_env,
        )
        print(f"VLA Autopsy API: {api_url}", flush=True)
        print(f"Next.js dashboard: http://127.0.0.1:{web_port}", flush=True)
        while web.poll() is None and api.poll() is None:
            time.sleep(0.25)
        return web.returncode or api.returncode or 0
    except KeyboardInterrupt:
        return 0
    finally:
        stop(web)
        stop(api)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(f"Development server error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
