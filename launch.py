"""First-run setup and a local-only server, using the prebuilt React interface."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv
import webbrowser
import threading
import platform

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
if sys.version_info[:2] not in {(3, 11), (3, 12)}:
    print("Please use Python 3.11 or 3.12 for this project.")
    raise SystemExit(1)
environment = ROOT / ".venv"
python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.exists():
    print("Creating the project's Python environment...")
    venv.EnvBuilder(with_pip=True).create(environment)
requirements = ROOT / "requirements.txt"
fingerprint = hashlib.sha256(
    b"".join(
        (ROOT / name).read_bytes()
        for name in [
            "requirements.txt",
            "requirements.lock",
            "launch.py",
            "backend/runtime_check.py",
        ]
    )
    + f"{sys.version_info[:2]}:{platform.system()}:{platform.machine()}".encode()
).hexdigest()
stamp = environment / ".helmetguard-dependencies"
ready = (
    subprocess.run(
        [str(python), "-m", "backend.runtime_check"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode
    == 0
)
if not stamp.exists() or stamp.read_text() != fingerprint or not ready:
    print(
        "Installing dependencies. First setup needs internet and may take several minutes."
    )
    subprocess.run(
        [str(python), "-m", "pip", "install", "--upgrade", "pip"], check=True
    )
    # CPU wheels avoid installing large NVIDIA libraries on a laptop without a GPU.
    torch_version, vision_version = (
        ("2.15.0", "0.29.2")
        if sys.platform == "darwin"
        else ("2.15.0+cpu", "0.29.2+cpu")
    )
    command = [
        str(python),
        "-m",
        "pip",
        "install",
        f"torch=={torch_version}",
        f"torchvision=={vision_version}",
    ]
    if sys.platform != "darwin":
        command += ["--index-url", "https://download.pytorch.org/whl/cpu"]
    subprocess.run(command, check=True)
    subprocess.run(
        [str(python), "-m", "pip", "install", "-r", str(requirements)], check=True
    )
    subprocess.run([str(python), "-m", "backend.runtime_check"], check=True)
    stamp.write_text(fingerprint)
if not (ROOT / "dist/index.html").is_file():
    print("The built React interface is missing. Run npm ci and npm run build first.")
    raise SystemExit(1)
if (
    not (ROOT / "models/best.pt").is_file()
    or not (ROOT / "models/yolov8n.pt").is_file()
):
    print(
        "Model files are missing. Both best.pt and yolov8n.pt belong in the models folder."
    )
    raise SystemExit(1)
print(
    "\nHelmetGuard is available at http://127.0.0.1:8000\nKeep this window open. Press Ctrl+C to stop.\n"
)
threading.Timer(3, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
raise SystemExit(
    subprocess.call(
        [
            str(python),
            "-m",
            "uvicorn",
            "backend.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ]
    )
)
