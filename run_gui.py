"""Masaüstü uygulaması: py run_gui.py"""

from pathlib import Path

from analysis.queries import load_service
from app.gui import DesktopApp

DATA = Path(__file__).parent / "data" / "processed" / "academics.json"

if __name__ == "__main__":
    service, report = load_service(DATA)
    DesktopApp(service).mainloop()
