# AI-assisted implementation; see ATTRIBUTION.md.
"""Run the downloaded model on loopback only."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command(binary=None, gpu=False):
    config = json.loads((ROOT / "models/local_llm.json").read_text())
    executable = (
        binary
        or shutil.which("llama-server")
        or str(ROOT / config["runtime_executable"])
    )
    if not Path(executable).is_file():
        raise RuntimeError(
            "Run python3 src/setup_local_model.py to install the local runtime, or pass --binary PATH."
        )
    model = ROOT / ".local_runtime" / config["model_file"]
    if not model.is_file() or model.stat().st_size != config["model_size_bytes"]:
        raise RuntimeError(
            "Model missing or incomplete. Run python3 src/setup_local_model.py."
        )
    result = [
        executable,
        "-m",
        str(model),
        "--alias",
        config["alias"],
        "--host",
        config["host"],
        "--port",
        str(config["port"]),
        "-c",
        str(config["context_tokens"]),
        "-np",
        "1",
        "-ngl",
        "99" if gpu else "0",
        "--jinja",
        "--reasoning",
        "off",
        "--no-webui",
        "--cors-origins",
        "http://127.0.0.1:8765,http://localhost:8765",
    ]
    if not gpu:
        result += ["--device", "none"]
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Start the local Qwen3 model; no API key required"
    )
    parser.add_argument(
        "--binary", help="Path to an existing official llama-server binary"
    )
    parser.add_argument(
        "--gpu",
        action="store_true",
        help="Use GPU offloading where Metal/CUDA access is available",
    )
    args = parser.parse_args()
    print(
        "Starting local Qwen3 4B on http://127.0.0.1:8081. Keep this terminal open.",
        flush=True,
    )
    try:
        subprocess.run(command(args.binary, args.gpu), cwd=ROOT, check=True)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
