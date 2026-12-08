# AI-assisted implementation; see ATTRIBUTION.md.
"""Run the dashboard and local model together."""
import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from run_local_model import command


def ready():
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:8081/v1/models", timeout=2
        ) as response:
            return any(
                item.get("id") == "qwen3-4b"
                for item in json.load(response).get("data", [])
            )
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8786)
    args = parser.parse_args()
    model = None
    runtime = ROOT / ".local_runtime"
    runtime.mkdir(exist_ok=True)
    with (runtime / "local-model.log").open("a") as log:
        try:
            if not ready():
                model = subprocess.Popen(
                    command(), cwd=ROOT, stdout=log, stderr=subprocess.STDOUT
                )
                print("Loading the local model…", flush=True)
                deadline = time.monotonic() + 120
                while not ready():
                    if model.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError(
                            "Local model did not start. See .local_runtime/local-model.log."
                        )
                    time.sleep(0.5)
            print(
                f"Local AI ready. Open http://127.0.0.1:{args.port}/#start", flush=True
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "src/serve_dashboard.py"),
                    "--port",
                    str(args.port),
                ],
                cwd=ROOT,
                check=True,
            )
        except KeyboardInterrupt:
            pass
        finally:
            if model is not None:
                model.terminate()
                try:
                    model.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    model.kill()


if __name__ == "__main__":
    main()
