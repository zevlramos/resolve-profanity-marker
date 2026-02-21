"""Entry point for Profanity Marker app."""

import logging
import os
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from app import config, resolve_api, vosk_refiner
from app.gui import MainWindow


def setup_logging():
    """Configure logging to file and console."""
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_dir = os.path.join(app_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)

    handlers = [logging.FileHandler(os.path.join(log_dir, "app.log"), encoding="utf-8")]
    if sys.stdout is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers
    )


def main():
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("Starting Profanity Marker app")

    app = QApplication(sys.argv)

    # Load config
    cfg = config.load()
    logger.info("Config loaded")

    # Connect to Resolve
    try:
        resolve, project, timeline = resolve_api.connect()
        logger.info("Connected to Resolve: %s", timeline.GetName())
    except RuntimeError as e:
        QMessageBox.critical(None, "Connection Error", str(e))
        sys.exit(1)

    # Load VOSK model
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = vosk_refiner.get_model_path(app_dir)
    if model_path:
        if vosk_refiner.load_model(model_path):
            logger.info("VOSK model loaded: %s", model_path)
        else:
            logger.warning("Failed to load VOSK model at %s", model_path)
    else:
        logger.warning("No VOSK model found in models/ directory")

    # Launch GUI
    window = MainWindow(project, cfg, config.save)
    window.show()
    QTimer.singleShot(0, window.activateWindow)
    QTimer.singleShot(0, window.raise_)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
