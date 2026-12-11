"""Proje Bağımlılıkları Kurulum Scripti (Tüm Ekip İçin Ortak).

Kullanım:
    py install_requirements.py          # Tüm kütüphaneleri kurar ve requirements.txt'yi günceller
    py install_requirements.py --check  # Sadece hangi paketlerin kurulu olduğunu kontrol eder

Ekip Arkadaşları İçin Not:
    Graf, algoritma, görselleştirme veya arayüz (Streamlit / Tkinter / PyVis vb.)
    kısımlarını geliştirirken ihtiyacınız olan yeni Python kütüphanelerini aşağıdaki
    `PACKAGES` sözlüğünde kendi bölümünüze eklemeniz yeterlidir.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import subprocess
import sys
from pathlib import Path

# ==============================================================================
# PROJE KÜTÜPHANELERİ — YENİ KÜTÜPHANELERİ İLGİLİ BÖLÜME EKLEYİN
# ==============================================================================
PACKAGES: dict[str, list[str]] = {
    "Web Scraping & Veri Toplama": [
        "requests>=2.31.0",
        "beautifulsoup4>=4.12.0",
        "selenium>=4.20.0",
        "playwright>=1.45.0",
        "pandas>=2.0.0",
    ],
    "Graf, Algoritma ve Görselleştirme": [
        # Graf ve görselleştirme ekibi gerekli kütüphaneleri aşağıya ekleyebilir:
        # "networkx>=3.2",
        # "matplotlib>=3.8",
    ],
    "Arayüz ve Bonus Özellikler": [
        # Arayüz / etkileşimli graf ekibi gerekli kütüphaneleri aşağıya ekleyebilir:
        # "streamlit>=1.35",
        # "pyvis>=0.3.2",
    ],
}

BASE_DIR = Path(__file__).resolve().parent
REQUIREMENTS_TXT = BASE_DIR / "requirements.txt"


def collect_packages() -> list[str]:
    """Sözlükteki tüm aktif paketleri sırayla tek listede toplar."""
    items: list[str] = []
    for pkg_list in PACKAGES.values():
        for pkg in pkg_list:
            clean = pkg.strip()
            if clean and not clean.startswith("#"):
                items.append(clean)
    return items


def sync_requirements_txt() -> None:
    """requirements.txt dosyasını bu scriptteki listeyle senkronize tutar."""
    lines = ["# Bu dosya install_requirements.py tarafından otomatik güncellenir.\n"]
    for group, pkg_list in PACKAGES.items():
        if not pkg_list:
            continue
        lines.append(f"\n# --- {group} ---\n")
        for pkg in pkg_list:
            lines.append(f"{pkg}\n")
    REQUIREMENTS_TXT.write_text("".join(lines), encoding="utf-8")


def package_base_name(spec: str) -> str:
    for sep in (">=", "<=", "==", "~=", "!=", ">", "<"):
        if sep in spec:
            return spec.split(sep, 1)[0].strip()
    return spec.strip()


def check_packages() -> None:
    """Kurulu ve eksik paketleri listeler."""
    print(f"Python yorumlayıcısı: {sys.executable}\n")
    missing = 0
    for group, pkg_list in PACKAGES.items():
        print(f"[{group}]")
        if not pkg_list:
            print("  (Henüz paket eklenmedi)")
            continue
        for spec in pkg_list:
            name = package_base_name(spec)
            try:
                ver = importlib.metadata.version(name)
                print(f"  [OK]   {spec:25s} (kurulu: {ver})")
            except importlib.metadata.PackageNotFoundError:
                print(f"  [EKSİK] {spec}")
                missing += 1
    print()
    if missing == 0:
        print("Tüm gerekli kütüphaneler kurulu.")
    else:
        print(f"{missing} eksik paket var. Kurmak için: py install_requirements.py")


def install_packages() -> None:
    """Tüm aktif kütüphaneleri aktif Python ortamına kurar."""
    sync_requirements_txt()
    pkgs = collect_packages()
    if not pkgs:
        print("Kurulacak paket bulunamadı.")
        return

    print(f"Python yorumlayıcısı : {sys.executable}")
    print(f"Kurulacak paketler   : {', '.join(pkgs)}\n")
    cmd = [sys.executable, "-m", "pip", "install", *pkgs]
    subprocess.check_call(cmd)
    print("\nKurulum başarıyla tamamlandı! (requirements.txt de güncellendi.)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Proje kütüphanelerini kurar veya kontrol eder.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Kurulum yapmadan sadece kurulu/eksik paketleri kontrol eder.",
    )
    args = parser.parse_args()
    if args.check:
        check_packages()
    else:
        install_packages()


if __name__ == "__main__":
    main()
