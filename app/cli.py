"""Komut satırı menüsü (yönerge 4.6)."""

from analysis.queries import QueryError
from app.operations import CHOICES, OPERATIONS, convert


def ask(service, question, kind, default):
    """Geçerli bir cevap gelene kadar sorar."""
    if kind in CHOICES:
        question += " (" + " / ".join(CHOICES[kind]) + ")"
    if default:
        question += f" [{default}]"
    while True:
        text = input(question + ": ") or default
        try:
            return convert(service, kind, text)
        except QueryError as error:
            print(error)


def print_table(title, columns, rows):
    print("\n" + title)
    if not rows:
        print("Sonuç bulunamadı.")
        return
    widths = [max(len(str(row[i])) for row in [columns] + rows) for i in range(len(columns))]
    print("-" * min(sum(widths) + 2 * len(widths), 120))
    for row in [columns] + rows:
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)).rstrip())


def run_menu(service):
    while True:
        print("\n=== AKADEMİK UZMANLIK AĞI ===")
        for number, (name, _, _) in enumerate(OPERATIONS, start=1):
            print(f"{number:2}. {name}")
        print(" 0. Çıkış")

        choice = input("Seçiminiz: ").strip()
        if choice == "0":
            break
        if not choice.isdecimal() or int(choice) > len(OPERATIONS):
            print("Geçersiz seçim.")
            continue

        name, function, fields = OPERATIONS[int(choice) - 1]
        print(f"\n--- {name} ---")
        values = [ask(service, *field) for field in fields]
        try:
            result = function(service, *values)
        except QueryError as error:
            print(error)
            continue
        if isinstance(result, tuple):
            print_table(*result)
        else:
            result.savefig("graf.png", dpi=150)
            print("Çizim graf.png dosyasına kaydedildi.")
        input("\nDevam etmek için Enter'a basın...")
