# AI-assisted implementation; see ATTRIBUTION.md.
"""Download the pinned local LLM/runtime into this project."""
import argparse
import hashlib
import json
import platform
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url, path, expected_sha):
    if path.is_file() and file_sha(path) == expected_sha:
        print(f"Already verified: {path.name}", flush=True)
        return
    temporary = path.with_suffix(path.suffix + ".part")
    offset = temporary.stat().st_size if temporary.exists() else 0
    request = urllib.request.Request(
        url, headers={"Range": f"bytes={offset}-"} if offset else {}
    )
    print(f"Downloading {path.name} to {path.parent}", flush=True)
    with urllib.request.urlopen(request, timeout=60) as response:
        append = offset and response.status == 206
        with temporary.open("ab" if append else "wb") as stream:
            while block := response.read(8 * 1024 * 1024):
                stream.write(block)
    if file_sha(temporary) != expected_sha:
        raise RuntimeError(f"Checksum mismatch: {path.name}")
    temporary.replace(path)
    print(f"SHA-256 verified: {path.name}", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Download Qwen3 4B, approximately 2.5 GB"
    )
    parser.add_argument(
        "--model-only",
        action="store_true",
        help="Use a separately installed llama-server on any supported OS",
    )
    args = parser.parse_args()
    config = json.loads((ROOT / "models/local_llm.json").read_text())
    runtime = ROOT / ".local_runtime"
    runtime.mkdir(exist_ok=True)
    download(
        config["model_url"], runtime / config["model_file"], config["model_sha256"]
    )
    if not args.model_only:
        if platform.system() != "Darwin" or platform.machine() != "arm64":
            raise SystemExit(
                "The bundled runtime is for Apple silicon. Model verified; install an official llama.cpp runtime for your OS and use --binary PATH."
            )
        archive = runtime / config["runtime_archive"]
        download(config["runtime_url"], archive, config["runtime_sha256"])
        with tarfile.open(archive) as stream:
            stream.extractall(runtime / "llama", filter="data")
    print(
        "Ready. Run python3 src/run_local_model.py, then python3 src/serve_dashboard.py.",
        flush=True,
    )


if __name__ == "__main__":
    main()
