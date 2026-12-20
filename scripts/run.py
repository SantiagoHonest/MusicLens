"""Start MusicLens services and stop them together.

`run.py dev` starts the API, the worker and Vite. `run.py start` serves the built interface.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "bin" / "python"
STARTUP_ORDER_DELAY = 1.0


def main() -> int:
    from musiclens_api.config import get_settings

    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    settings = get_settings()
    services = {
        "api": [str(PYTHON), "-m", "musiclens_api.main"],
        "worker": [str(PYTHON), "-m", "musiclens_api.worker"],
    }
    address = f"http://127.0.0.1:{settings.port}"
    if mode == "dev":
        services["web"] = ["npm", "run", "dev", "--prefix", str(ROOT / "apps" / "web")]
        address = f"http://127.0.0.1:{settings.web_port}"
    processes = {}
    for name, command in services.items():
        processes[name] = subprocess.Popen(command, cwd=ROOT, env=os.environ)
        time.sleep(STARTUP_ORDER_DELAY)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"\n  MusicLens: {address}\n  Ctrl+C para cerrar\n", flush=True)
    try:
        while True:
            for name, process in processes.items():
                if process.poll() is not None:
                    print(f"El servicio «{name}» se ha detenido (código {process.returncode}).", file=sys.stderr)
                    return 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes.values():
            process.terminate()
        for process in processes.values():
            try:
                process.wait(8)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    sys.exit(main())
