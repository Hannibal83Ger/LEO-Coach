"""Trainer knowledge editor. Explicit saves only, pinned to the current career."""
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

import trainer_memory as m


def open_panel(owner, u, folder, scope, snapshot):
    club, revision, day, tactic, games = snapshot()
    win = tk.Toplevel(owner)
    win.title("LEO HOME · Trainerwissen")
    win.geometry("920x680")
    win.configure(bg=u.BG)
    form = u.frm(win)
    form.pack(fill="both", expand=True, padx=14, pady=12)
    u.lbl(form, f"TRAINERWISSEN · {club}", size=17, bold=True).pack(anchor="w")
    u.lbl(form, "Nur dieser Verein und diese Karriere. Vorschläge bleiben offen, bis du sie bestätigst.",
          size=10, color=u.MUTED).pack(anchor="w", pady=6)
    top = u.frm(form)
    top.pack(fill="x")
    kind, status = tk.StringVar(value="Beobachtung"), tk.StringVar(value="Offen")
    ttk.Combobox(top, state="readonly", textvariable=kind, values=m.KINDS, width=23).pack(side="left")
    ttk.Combobox(top, state="readonly", textvariable=status, values=m.STATES, width=15).pack(side="left", padx=6)

    def field(parent, label, initial="", width=32, *, options=None, side="left"):
        wrap = u.frm(parent)
        wrap.pack(side=side, fill="x", expand=True, padx=3, pady=3)
        u.lbl(wrap, label, size=9, color=u.MUTED).pack(anchor="w")
        value = tk.StringVar(value=initial)
        widget = (ttk.Entry(wrap, textvariable=value, width=width) if options is None else
                  ttk.Combobox(wrap, textvariable=value, values=options, state="readonly", width=width))
        widget.pack(fill="x")
        return value

    text_row = u.frm(form)
    text_row.pack(fill="x")
    title = field(text_row, "Titel")
    note = field(text_row, "Notiz oder Ergebnis", width=49)
    extra = u.frm(form)
    a = u.frm(extra)
    a.pack(fill="x")
    original = field(a, "Ausgangstaktik", tactic or "")
    change = field(a, "Beschlossene oder vorgeschlagene Änderung")
    goal = field(a, "Ziel")
    b = u.frm(extra)
    b.pack(fill="x")
    comps = sorted({g["competition"] for g in games if g.get("competition")})
    comp = field(b, "Wettbewerb", comps[0] if len(comps) == 1 else "", width=16, options=comps)
    metric = field(b, "Messgröße", m.METRICS["xga"], width=17, options=tuple(m.METRICS.values()))
    size = field(b, "Anzahl Vergleichsspiele", "5", width=10, options=tuple(str(n) for n in range(1,11)))
    where = u.frm(form)
    where.pack(fill="x", pady=7)
    hint = tk.StringVar(value=f"Stand bei Öffnung: {day or 'unbekannt'}")
    u.lbl(form, textvariable=hint, size=10, color=u.MUTED, wraplength=800).pack(anchor="w")
    listing = tk.Listbox(form, bg=u.PANEL, fg=u.INK, exportselection=False)
    listing.pack(fill="both", expand=True, pady=5)
    body = tk.Text(form, height=8, wrap="word", bg=u.PANEL, fg=u.INK, state="disabled")
    body.pack(fill="x")
    rows = []

    def show(lines):
        body.configure(state="normal")
        body.delete("1.0", "end")
        body.insert("1.0", "\n".join(lines))
        body.configure(state="disabled")

    def selection():
        index = listing.curselection()
        return rows[index[0]] if index else None

    def inspect(_=None):
        row = selection()
        if not row:
            return show([])
        lines = [row["titel"], f"{row['kind']} · {row['status']} · {row['day'] or 'FM-Datum offen'}"]
        labels = (("detail","Notiz"), ("ausgangstaktik","Ausgangstaktik"), ("änderung","Änderung"), ("ziel","Ziel"))
        lines += [f"{label}: {row[key]}" for key, label in labels if row.get(key)]
        _, _, _, _, current_games = snapshot()
        if comparison := m.evaluate(row, current_games):
            fmt = lambda value: str(value) if value is not None else "nicht belegt"
            lines += [f"{comparison['messgröße']}: {fmt(comparison['vorher'])} → {fmt(comparison['nachher'])}",
                      f"{comparison['spiele_mit_messwert']}/{comparison['spiele_geplant']} Folgespiele mit Messwert",
                      comparison["einschränkung"]]
        show(lines)

    def refresh():
        try:
            rows[:] = m.records(folder, scope, 100)
        except (sqlite3.Error, OSError):
            hint.set("Trainerwissen ist gerade nicht lesbar.")
            return
        listing.delete(0, "end")
        for r in rows:
            listing.insert("end", f"{r['day'] or '—'}  ·  {r['status']}  ·  {r['kind']}  ·  {r['titel']}")
        show([])

    def save():
        if snapshot()[1] != revision:
            hint.set("Spielstand gewechselt. Trainerwissen neu öffnen.")
            return
        if status.get() == "Bestätigt" and kind.get() in ("Taktische Entscheidung","Experiment") and not messagebox.askyesno(
                "Entscheidung bestätigen", "Als deine beschlossene Änderung speichern? Das ändert nichts in FM.", parent=win):
            return
        try:
            m.add(folder, scope, kind.get(), status.get(), title.get(), detail=note.get(),
                  day=day, revision=revision, tactic=original.get() if kind.get()=="Experiment" else "",
                  change=change.get() if kind.get()=="Experiment" else "", goal=goal.get() if kind.get()=="Experiment" else "",
                  competition=comp.get(), metric=next(k for k,v in m.METRICS.items() if v==metric.get()),
                  size=int(size.get()), games=games)
        except (ValueError, StopIteration, sqlite3.Error, OSError) as exc:
            hint.set(str(exc) if isinstance(exc, ValueError) else "Trainerwissen konnte nicht gespeichert werden.")
            return
        title.set("")
        note.set("")
        change.set("")
        goal.set("")
        refresh()
        hint.set("Lokal gespeichert. FM wurde nicht verändert.")

    def confirm():
        row=selection()
        now=snapshot()
        if now[1]!=revision:
            hint.set("Spielstand gewechselt. Trainerwissen neu öffnen.")
            return
        if not row or row["kind"] not in ("Experiment","Taktische Entscheidung") or row["status"]!="Offen":
            hint.set("Wähle ein offenes Experiment oder eine offene taktische Entscheidung.")
            return
        if not messagebox.askyesno("Entscheidung bestätigen", "Als deine beschlossene Änderung speichern? Das ändert nichts in FM.", parent=win):
            return
        try:
            if m.confirm(folder,scope,row["id"],day=now[2],revision=now[1],games=now[4]):
                refresh()
                hint.set("Bestätigt. Der aktuelle Stand ist als Ausgangspunkt gespeichert.")
        except (ValueError,sqlite3.Error,OSError) as exc:
            hint.set(str(exc) if isinstance(exc,ValueError) else "Eintrag konnte nicht bestätigt werden.")

    def delete():
        row = selection()
        if row and messagebox.askyesno("Eintrag löschen", "Diesen Eintrag lokal löschen?", parent=win):
            try:
                m.remove(folder,scope,row["id"])
                refresh()
            except (sqlite3.Error,OSError):
                hint.set("Eintrag konnte nicht gelöscht werden.")

    def reveal(*_):
        if kind.get() == "Experiment":
            extra.pack(fill="x", before=where)
        else:
            extra.pack_forget()

    kind.trace_add("write", reveal)
    listing.bind("<<ListboxSelect>>", inspect)
    u.btn(where, "Lokal speichern",save,primary=True).pack(side="left",padx=3)
    u.btn(where, "Auswahl bestätigen",confirm).pack(side="left",padx=3)
    u.btn(where, "Auswahl löschen",delete).pack(side="left",padx=3)
    u.btn(where, "Vergleich aktualisieren",inspect).pack(side="left",padx=3)
    refresh()
    return win
