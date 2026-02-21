#!/usr/bin/env python
"""
One-time setup script for Profanity Marker app.

Creates venv, installs dependencies, downloads VOSK model,
and generates a launcher stub for DaVinci Resolve.
"""

import os
import platform
import subprocess
import sys
import urllib.request
import zipfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(APP_DIR, "venv")
MODELS_DIR = os.path.join(APP_DIR, "models")
VOSK_MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-en-us-0.22.zip"
VOSK_MODEL_NAME = "vosk-model-en-us-0.22"


def get_venv_python():
    if platform.system() == "Windows":
        return os.path.join(VENV_DIR, "Scripts", "python.exe")
    return os.path.join(VENV_DIR, "bin", "python")


def get_resolve_scripts_dir():
    if platform.system() == "Windows":
        base = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design",
                            "DaVinci Resolve", "Support", "Fusion", "Scripts", "Utility")
    elif platform.system() == "Darwin":
        base = os.path.expanduser(
            "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility")
    else:
        base = os.path.expanduser(
            "~/.local/share/DaVinci Resolve/Fusion/Scripts/Utility")
    return base


def create_venv():
    print("Creating virtual environment...")
    subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
    print(f"  Created at: {VENV_DIR}")


def install_deps():
    print("Installing dependencies...")
    pip = get_venv_python()
    req = os.path.join(APP_DIR, "requirements.txt")
    subprocess.check_call([pip, "-m", "pip", "install", "--upgrade", "pip"],
                          stdout=subprocess.DEVNULL)
    subprocess.check_call([pip, "-m", "pip", "install", "-r", req])
    print("  Dependencies installed.")


def download_vosk_model():
    model_path = os.path.join(MODELS_DIR, VOSK_MODEL_NAME)
    if os.path.exists(model_path):
        print(f"VOSK model already exists at: {model_path}")
        return

    os.makedirs(MODELS_DIR, exist_ok=True)
    zip_path = os.path.join(MODELS_DIR, f"{VOSK_MODEL_NAME}.zip")

    print(f"Downloading VOSK model (~1.8GB)...")
    urllib.request.urlretrieve(VOSK_MODEL_URL, zip_path)

    print("Extracting model...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(MODELS_DIR)

    os.remove(zip_path)
    print(f"  Model installed at: {model_path}")


def create_launcher():
    scripts_dir = get_resolve_scripts_dir()
    os.makedirs(scripts_dir, exist_ok=True)

    launcher_path = os.path.join(scripts_dir, "Profanity Marker (External).py")
    venv_python = get_venv_python()
    if platform.system() == "Windows":
        venv_pythonw = venv_python.replace("python.exe", "pythonw.exe")
    else:
        venv_pythonw = venv_python

    content = f'''"""
Profanity Marker (External App)
Launches the standalone Profanity Marker GUI.
"""
import subprocess
import sys

subprocess.Popen(
    [r"{venv_pythonw}", "-m", "app.main"],
    cwd=r"{APP_DIR}",
    creationflags=0x00000008 if sys.platform == "win32" else 0  # DETACHED_PROCESS
)
print("Profanity Marker: Launching external app...")
'''

    with open(launcher_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"  Launcher created at: {launcher_path}")


def main():
    print("=" * 50)
    print("Profanity Marker - Setup")
    print("=" * 50)

    if not os.path.exists(VENV_DIR):
        create_venv()
    else:
        print(f"Venv already exists at: {VENV_DIR}")

    install_deps()
    download_vosk_model()

    print("\nCreating Resolve launcher...")
    create_launcher()

    print("\n" + "=" * 50)
    print("Setup complete!")
    print(f"  Run the app: cd {APP_DIR} && {get_venv_python()} -m app.main")
    print("  Or launch from Resolve: Workspace > Scripts > Utility > Profanity Marker (External)")
    print("=" * 50)


if __name__ == "__main__":
    main()
