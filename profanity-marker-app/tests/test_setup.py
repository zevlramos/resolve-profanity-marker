"""Tests that verify setup.py produced the expected artifacts.

Run AFTER setup.py has been executed. These tests check that
the venv, dependencies, VOSK model, and launcher stub are all
in the expected locations.
"""

import importlib
import os
import platform
import subprocess
import sys

import pytest

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_DIR = os.path.join(APP_DIR, "venv")
MODELS_DIR = os.path.join(APP_DIR, "models")
VOSK_MODEL_NAME = "vosk-model-small-en-us-0.15"


def _venv_python():
    if platform.system() == "Windows":
        return os.path.join(VENV_DIR, "Scripts", "python.exe")
    return os.path.join(VENV_DIR, "bin", "python")


def _resolve_scripts_dir():
    if platform.system() == "Windows":
        return os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design",
                            "DaVinci Resolve", "Support", "Fusion", "Scripts", "Comp")
    elif platform.system() == "Darwin":
        return os.path.expanduser(
            "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Comp")
    return os.path.expanduser(
        "~/.local/share/DaVinci Resolve/Fusion/Scripts/Comp")


class TestVenv:
    """Verify the virtual environment was created correctly."""

    def test_venv_directory_exists(self):
        assert os.path.isdir(VENV_DIR), f"venv not found at {VENV_DIR}"

    def test_venv_python_exists(self):
        python = _venv_python()
        assert os.path.isfile(python), f"venv python not found at {python}"

    def test_venv_python_runs(self):
        python = _venv_python()
        result = subprocess.run(
            [python, "--version"], capture_output=True, text=True, timeout=10
        )
        assert result.returncode == 0
        assert "Python" in result.stdout


class TestDependencies:
    """Verify all required packages are importable from the venv."""

    REQUIRED_PACKAGES = [
        ("vosk", "vosk"),
        ("av", "av"),
        ("PySide6", "PySide6"),
        ("better_profanity", "better_profanity"),
        ("pytest", "pytest"),
    ]

    @pytest.mark.parametrize("import_name,label", REQUIRED_PACKAGES,
                             ids=[p[1] for p in REQUIRED_PACKAGES])
    def test_package_importable(self, import_name, label):
        """Each required package should be importable from the venv python."""
        python = _venv_python()
        result = subprocess.run(
            [python, "-c", f"import {import_name}; print('ok')"],
            capture_output=True, text=True, timeout=15
        )
        assert result.returncode == 0, (
            f"Failed to import {label}:\nstderr: {result.stderr}"
        )
        assert "ok" in result.stdout


class TestVoskModel:
    """Verify the VOSK speech model was downloaded and extracted."""

    def test_models_directory_exists(self):
        assert os.path.isdir(MODELS_DIR), f"models/ not found at {MODELS_DIR}"

    def test_model_directory_exists(self):
        model_path = os.path.join(MODELS_DIR, VOSK_MODEL_NAME)
        assert os.path.isdir(model_path), f"Model not found at {model_path}"

    def test_model_contains_expected_files(self):
        """VOSK models should contain at minimum a conf/ dir and some .mdl files."""
        model_path = os.path.join(MODELS_DIR, VOSK_MODEL_NAME)
        contents = os.listdir(model_path)
        # Small model should have these typical directories/files
        assert len(contents) > 0, "Model directory is empty"
        # Check for the VOSK model config file
        has_conf = any("conf" in c.lower() for c in contents)
        assert has_conf, f"No conf file/dir in model. Found: {contents}"

    def test_no_leftover_zip(self):
        """The zip file should be cleaned up after extraction."""
        zip_path = os.path.join(MODELS_DIR, f"{VOSK_MODEL_NAME}.zip")
        assert not os.path.exists(zip_path), "Zip file was not cleaned up"


class TestLauncherStub:
    """Verify the Resolve launcher script was created."""

    def test_launcher_file_exists(self):
        launcher = os.path.join(_resolve_scripts_dir(), "Profanity Marker (External).py")
        assert os.path.isfile(launcher), f"Launcher not found at {launcher}"

    def test_launcher_contains_venv_python_path(self):
        launcher = os.path.join(_resolve_scripts_dir(), "Profanity Marker (External).py")
        content = open(launcher, encoding="utf-8").read()
        venv_python = _venv_python()
        assert venv_python in content, "Launcher does not reference venv python"

    def test_launcher_contains_main_script_path(self):
        launcher = os.path.join(_resolve_scripts_dir(), "Profanity Marker (External).py")
        content = open(launcher, encoding="utf-8").read()
        main_script = os.path.join(APP_DIR, "app", "main.py")
        assert main_script in content, "Launcher does not reference app/main.py"
