#!/usr/bin/env python
"""
Uninstall script for Profanity Marker app.

Removes venv, VOSK model, and the Resolve launcher stub.
"""

import os
import platform
import shutil

APP_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(APP_DIR, "venv")
MODELS_DIR = os.path.join(APP_DIR, "models")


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


def main():
    print("=" * 50)
    print("Profanity Marker - Uninstall")
    print("=" * 50)

    # Remove venv
    if os.path.exists(VENV_DIR):
        print(f"Removing venv: {VENV_DIR}")
        shutil.rmtree(VENV_DIR)
        print("  Removed.")
    else:
        print("Venv not found, skipping.")

    # Remove VOSK models
    if os.path.exists(MODELS_DIR):
        print(f"Removing models: {MODELS_DIR}")
        shutil.rmtree(MODELS_DIR)
        print("  Removed.")
    else:
        print("Models not found, skipping.")

    # Remove launcher stub
    launcher_path = os.path.join(get_resolve_scripts_dir(), "Profanity Marker (External).py")
    if os.path.exists(launcher_path):
        print(f"Removing launcher: {launcher_path}")
        os.remove(launcher_path)
        print("  Removed.")
    else:
        print("Launcher not found, skipping.")

    print("\n" + "=" * 50)
    print("Uninstall complete.")
    print("=" * 50)


if __name__ == "__main__":
    main()
