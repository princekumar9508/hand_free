"""Install in a project-local virtual environment, then run GlideDesk."""

import hashlib
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
VOICE = "vosk-model-small-en-us-0.15"
SHA256 = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"


def install_voice(cancel=None, progress=None):
    target = ROOT / "model"
    if (target / "am" / "final.mdl").is_file() or os.getenv("VOSK_MODEL"):
        return
    print(
        "Downloading the English speech model (40 MB) from alphacephei.com...",
        flush=True,
    )
    with tempfile.TemporaryDirectory(dir=ROOT) as name:
        tmp = Path(name)
        path = tmp / "model.zip"
        digest = hashlib.sha256()
        with (
            urllib.request.urlopen(
                f"https://alphacephei.com/vosk/models/{VOICE}.zip", timeout=45
            ) as req,
            path.open("wb") as out,
        ):
            last_mb = 0
            while block := req.read(1024 * 256):
                if cancel is not None and cancel.is_set():
                    raise InterruptedError
                digest.update(block)
                out.write(block)
                mb = out.tell() // (1024 * 1024)
                if progress and mb > last_mb:
                    last_mb = mb
                    progress(mb)
        if digest.hexdigest() != SHA256:
            raise ValueError("Speech download failed integrity check.")
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        (tmp / VOICE).rename(target)


def install_packages():
    print(
        "First setup: installing required packages. This can take a few minutes.",
        flush=True,
    )
    command = [
        str(PYTHON),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--quiet",
        "--no-input",
        "--retries",
        "2",
        "-r",
        "requirements.txt",
    ]
    started = time.monotonic()
    with subprocess.Popen(command) as proc:
        while True:
            try:
                code = proc.wait(timeout=10)
                break
            except subprocess.TimeoutExpired:
                elapsed = int(time.monotonic() - started)
                print(f"Installing packages... {elapsed}s elapsed.", flush=True)
                if elapsed >= 600:
                    proc.kill()
                    sys.exit(
                        "Setup timed out. Check your internet connection and restart the launcher."
                    )
        if code:
            sys.exit(
                "Package installation failed. Check the error above and your internet connection."
            )


def main():
    if sys.version_info < (3, 11):
        sys.exit("Install 64-bit Python 3.12 and run again.")
    print(
        "GlideDesk setup and status only. Enter commands in the floating bar, not here.",
        flush=True,
    )
    os.chdir(ROOT)
    if not PYTHON.exists():
        print("Preparing the GlideDesk environment...", flush=True)
        venv.create(ENV, with_pip=True)
    marker = ENV / "glide-version"
    version = hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != version:
        install_packages()
        marker.write_text(version)
    if "--voice" in sys.argv:
        try:
            install_voice()
        except (OSError, ValueError, zipfile.BadZipFile) as err:
            print(f"Speech setup failed ({err}). Text mode is available.", flush=True)
    if "--install-only" not in sys.argv:
        print(
            "Starting GlideDesk. Look for the bar at the top of your screen.",
            flush=True,
        )
        return subprocess.call([str(PYTHON), "-u", "main.py"])


if __name__ == "__main__":
    sys.exit(main())
