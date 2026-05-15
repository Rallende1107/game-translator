import sys
import os

# Ensure imports resolve from project root
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.config import config
from core.i18n import load_locale

# Load UI locale before building any widgets
load_locale(config.get("ui_language", "es"))

from gui.app import GameTranslatorApp

if __name__ == "__main__":
    app = GameTranslatorApp()
    app.run()
