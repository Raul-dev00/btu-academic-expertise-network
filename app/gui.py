"""Tkinter masaüstü uygulaması."""

import tkinter as tk
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

from analysis.queries import QueryError, search_key
from app.operations import CHOICES, OPERATIONS, convert


class DesktopApp(tk.Tk):
    def __init__(self, service):
        super().__init__()
        self.service = service
        self.title("Akademik Uzmanlık Ağı")
        self.geometry("1200x720")

        # Açılır listelerde gösterilecek seçenekler
        self.options = {
            "academic": sorted(service.by_label, key=search_key),
            "area": service.areas,
            "university": service.universities,
            "university_or_all": service.universities,
            **CHOICES,
        }

        self.menu = tk.Listbox(self, width=36, font=("Segoe UI", 10), exportselection=False)
        self.menu.pack(side="left", fill="y", padx=10, pady=10)
        for name, _, _ in OPERATIONS:
            self.menu.insert("end", name)
        self.menu.bind("<<ListboxSelect>>", self.show_form)

        self.form = ttk.Frame(self)
        self.form.pack(anchor="w", padx=10, pady=10)
        self.result = ttk.Frame(self)
        self.result.pack(fill="both", expand=True, padx=10, pady=10)

        self.menu.selection_set(0)
        self.show_form()

    def show_form(self, event=None):
        """Seçilen işlemin giriş kutularını oluşturur."""
        self.clear(self.form)
        self.clear(self.result)
        name, self.function, self.fields = OPERATIONS[self.menu.curselection()[0]]
        ttk.Label(self.form, text=name, font=("Segoe UI", 15, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        self.boxes = []
        for row, (question, kind, default) in enumerate(self.fields, start=1):
            ttk.Label(self.form, text=question).grid(row=row, column=0, sticky="w", padx=(0, 10))
            if kind in self.options:
                box = ttk.Combobox(self.form, width=60, values=self.options[kind])
                if kind not in CHOICES:
                    box.configure(postcommand=lambda b=box, k=kind: self.filter_options(b, k))
            else:
                box = ttk.Entry(self.form, width=60)
            box.insert(0, default)
            box.bind("<Return>", self.run)
            box.grid(row=row, column=1, sticky="ew", pady=3)
            self.boxes.append(box)
        ttk.Button(self.form, text="Çalıştır", command=self.run).grid(
            row=len(self.fields) + 1, column=0, sticky="w", pady=8)

    def filter_options(self, box, kind):
        """Liste açılınca yalnızca yazılan metne uyan seçenekleri gösterir."""
        key = search_key(box.get())
        box["values"] = [name for name in self.options[kind] if key in search_key(name)]

    def run(self, event=None):
        try:
            values = [convert(self.service, kind, box.get())
                      for box, (_, kind, _) in zip(self.boxes, self.fields)]
            result = self.function(self.service, *values)
        except QueryError as error:
            messagebox.showwarning("Uyarı", str(error))
            return
        self.clear(self.result)
        if isinstance(result, tuple):
            self.show_table(*result)
        else:
            self.show_figure(result)

    def show_table(self, title, columns, rows):
        ttk.Label(self.result, text=title, font=("Segoe UI", 11, "bold"), wraplength=850).pack(
            anchor="w", pady=5)
        if not rows:
            ttk.Label(self.result, text="Sonuç bulunamadı.").pack(anchor="w")
            return
        table = ttk.Treeview(self.result, columns=columns, show="headings")
        scrollbar = ttk.Scrollbar(self.result, command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        for i, column in enumerate(columns):
            longest = max(len(str(row[i])) for row in [columns] + rows)
            table.heading(column, text=column, anchor="w")
            table.column(column, width=min(longest * 7 + 20, 400))
        for row in rows:
            table.insert("", "end", values=row)
        scrollbar.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)

    def show_figure(self, figure):
        canvas = FigureCanvasTkAgg(figure, self.result)
        NavigationToolbar2Tk(canvas, self.result)  # yakınlaştırma ve kaydetme düğmeleri
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def clear(self, frame):
        for widget in frame.winfo_children():
            widget.destroy()
