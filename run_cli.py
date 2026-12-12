"""Komut satırı uygulaması: py run_cli.py"""

from pathlib import Path

from analysis.queries import load_service
from app.cli import run_menu

DATA = Path(__file__).parent / "data" / "processed" / "academics.json"

if __name__ == "__main__":
    service, report = load_service(DATA)
    print(report.format_report())
    print(service.networks.summary())
    run_menu(service)
