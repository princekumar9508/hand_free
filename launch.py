"""Install in a project-local virtual environment, then run GlideDesk."""

import hashlib
import os
import subprocess
import sys
import tempfile
import urllib.request
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
VOICE = "vosk-model-small-en-us-0.15"
SHA256 = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"


def install_voice():
    target = ROOT / "model"
    if (target / "am" / "final.mdl").is_file() or os.getenv("VOSK_MODEL"):
        return
    print(
        "Downloading the English speech model (40 MB) from alphacephei.com…", flush=True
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
            while block := req.read(1024 * 256):
                digest.update(block)
                out.write(block)
        if digest.hexdigest() != SHA256:
            raise ValueError("Speech download failed integrity check.")
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        (tmp / VOICE).rename(target)


def main():
    if sys.version_info < (3, 11):
        sys.exit("Install 64-bit Python 3.12 and run again.")
    os.chdir(ROOT)
    if not PYTHON.exists():
        print("Setting up the GlideDesk environment…", flush=True)
        venv.create(ENV, with_pip=True)
    marker = ENV / "glide-version"
    version = hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != version:
        subprocess.run(
            [str(PYTHON), "-m", "pip", "install", "-r", "requirements.txt"], check=True
        )
        marker.write_text(version)
    if "--voice" in sys.argv:
        try:
            install_voice()
        except (OSError, ValueError, zipfile.BadZipFile) as err:
            print(f"Speech setup failed ({err}). Text mode is available.", flush=True)
    if "--install-only" not in sys.argv:
        return subprocess.call([str(PYTHON), "main.py"])


if __name__ == "__main__":
    sys.exit(main())
