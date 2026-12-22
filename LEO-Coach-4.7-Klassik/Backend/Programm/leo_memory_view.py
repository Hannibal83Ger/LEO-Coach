"""Native memory panel. Scope is captured on open, not silently switched."""
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

import leo_memory as m


def open_panel(owner, u, folder, scope, club):
    win = tk.Toplevel(owner)
    win.title("LEO KI · Gedächtnis")
    win.geometry("785x610")
    win.configure(bg=u.BG)
    frame = u.frm(win)
    frame.pack(fill="both", expand=True, padx=16, pady=14)
    u.lbl(frame, "GEDÄCHTNIS", 16, bold=True).pack(anchor="w")
    u.lbl(frame, "Lokal. Nur ausdrücklich gespeicherte Notizen, keine Chatprotokolle.", 10).pack(anchor="w")
    u.lbl(frame, f"Erfahrungen: {club or 'kein eindeutig betreuter Verein geladen'}", 10).pack(anchor="w", pady=5)
    u.lbl(frame, str(folder), 9, wraplength=700).pack(anchor="w")
    menu = u.frm(frame)
    menu.pack(fill="x", pady=(8, 3))
    options = list(m.KINDS) if m.scope_key(scope) else ["Erinnerung"]
    choice = tk.StringVar(value=options[0])
    ttk.Combobox(menu, state="readonly", values=options, textvariable=choice, width=17).pack(side="left")
    hint = tk.StringVar(value=m.KINDS[choice.get()])
    choice.trace_add("write", lambda *_: hint.set(m.KINDS.get(choice.get(), "")))
    u.lbl(menu, textvariable=hint, size=10).pack(side="left", padx=8)
    entry = tk.Text(frame, height=4, wrap="word", bg=u.PANEL, fg=u.INK, insertbackground=u.INK)
    entry.pack(fill="x", pady=(0, 5))
    controls = u.frm(frame)
    controls.pack(fill="x")
    status = tk.StringVar()
    rows = []
    items = tk.Listbox(frame, bg=u.PANEL, fg=u.INK, exportselection=False)
    detail = tk.Text(frame, height=5, wrap="word", bg=u.PANEL, fg=u.INK, state="disabled")
    def show_note(text):
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("1.0", text)
        detail.configure(state="disabled")
    def selected():
        i = items.curselection()
        return rows[i[0]] if i and i[0] < len(rows) else None
    def select(_=None):
        row = selected()
        show_note(row["note"] if row else "")
    def refresh():
        try:
            rows[:] = m.list_notes(folder, scope)
        except (OSError, sqlite3.Error):
            rows.clear()
            status.set("Gedächtnisdatei nicht lesbar.")
        items.delete(0, "end")
        for row in rows:
            text = " ".join(row["note"].split())
            items.insert("end", f'{row["stamp"][:10]}  ·  {row["kind"]}  ·  {text[:95]}')
        show_note("")
    def save():
        try:
            m.save(folder, choice.get(), scope, entry.get("1.0", "end-1c"))
        except ValueError as exc:
            status.set(str(exc))
            return
        except (OSError, sqlite3.Error):
            status.set("Gedächtnisdatei nicht beschreibbar.")
            return
        entry.delete("1.0", "end")
        status.set("Lokal gespeichert.")
        refresh()
    def forget():
        row = selected()
        if not row or not messagebox.askyesno("Notiz löschen", "Diese gespeicherte Notiz löschen?", parent=win):
            return
        try:
            m.delete(folder, row["id"], scope)
        except (OSError, sqlite3.Error):
            status.set("Notiz konnte nicht gelöscht werden.")
            return
        status.set("Notiz gelöscht.")
        refresh()
    def welcome():
        letter = tk.Toplevel(win)
        letter.title("Willkommen zu Hause, LEO")
        letter.geometry("590x660")
        text = tk.Text(letter, wrap="word", bg=u.PANEL, fg=u.INK, padx=16, pady=12)
        text.pack(fill="both", expand=True)
        text.insert("1.0", m.WELCOME)
        text.configure(state="disabled")
    u.btn(controls, "Notiz speichern", save, primary=True).pack(side="left")
    u.btn(controls, "Ausgewählte Notiz löschen", forget).pack(side="left", padx=6)
    u.btn(controls, "Willkommensbrief", welcome).pack(side="right")
    u.lbl(frame, textvariable=status, size=10).pack(anchor="w", pady=4)
    items.pack(fill="both", expand=True)
    items.bind("<<ListboxSelect>>", select)
    detail.pack(fill="x", pady=(6, 0))
    refresh()
    return win
