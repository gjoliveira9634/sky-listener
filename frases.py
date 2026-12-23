"""Local opt-in phrase library, opened from the tray."""

import tkinter as tk
from tkinter import ttk, messagebox
import commands
import listener

BG = "#101c2a"
CARD = "#192b3c"
HOVER = "#233d52"
INK = "#f1f6fb"
DIM = "#b4cada"
MINT = "#73e5c2"
CORAL = "#ffae94"
FONT = "Segoe UI"


class Library:
    def __init__(self, win, book):
        self.win = win
        self.book = book
        self.current = "Ativas"
        self.query = tk.StringVar()
        win.title("Sky Listener  •  Frases")
        win.configure(bg=BG)
        win.minsize(720, 525)
        win.geometry("790x620")
        win.bind("<Escape>", lambda event: win.destroy())
        self.label(win, "SKY   /   LISTENER", 10, MINT, True).pack(
            anchor="w", padx=26, pady=(19, 4)
        )
        self.label(win, "Frases de voz", 21, INK, True).pack(anchor="w", padx=26)
        self.label(
            win,
            "Use Sky ou Skydive em qualquer horário. A escuta volta ao fechar esta janela.",
            10,
            DIM,
        ).pack(anchor="w", padx=26, pady=(4, 14))
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=26)
        self.tabs = {}
        for name in ("Ativas", "Opcionais", "Excluídas"):
            b = self.button(bar, name, lambda n=name: self.switch(n))
            b.pack(side="left", padx=(0, 6))
            self.tabs[name] = b
        search = tk.Frame(bar, bg=CARD)
        search.pack(side="right", fill="y")
        self.label(search, "Buscar", 9, DIM).pack(side="left", padx=7)
        self.entry = tk.Entry(
            search,
            textvariable=self.query,
            width=20,
            relief="flat",
            bg=CARD,
            fg=INK,
            insertbackground=MINT,
            font=(FONT, 10),
        )
        self.entry.pack(side="right", padx=5)
        self.query.trace_add("write", lambda *_: self.draw())
        win.bind("<Control-f>", lambda _: self.entry.focus_set())
        foot = tk.Frame(win, bg=BG)
        foot.pack(side="bottom", fill="x", padx=26, pady=16)
        self.message = self.label(foot, "", 10, DIM)
        self.message.pack(side="left", anchor="center")
        self.button(foot, "Concluir", win.destroy, MINT, BG).pack(side="right")
        body = tk.Frame(win, bg=CARD)
        body.pack(fill="both", expand=True, padx=26, pady=(15, 0))
        self.canvas = tk.Canvas(body, bg=CARD, highlightthickness=0)
        style = ttk.Style(win)
        style.theme_use("clam")
        style.configure(
            "Vertical.TScrollbar",
            background=HOVER,
            troughcolor=CARD,
            bordercolor=CARD,
            arrowcolor=DIM,
            lightcolor=HOVER,
            darkcolor=HOVER,
        )
        scroll = ttk.Scrollbar(body, command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(fill="both", expand=True)
        self.rows = tk.Frame(self.canvas, bg=CARD)
        frame_id = self.canvas.create_window(0, 0, anchor="nw", window=self.rows)
        self.canvas.bind(
            "<Configure>", lambda e: self.canvas.itemconfigure(frame_id, width=e.width)
        )
        self.rows.bind(
            "<Configure>",
            lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        win.bind(
            "<MouseWheel>",
            lambda e: self.canvas.yview_scroll(-int(e.delta / 120), "units"),
        )
        self.draw()
        win.lift()
        win.attributes("-topmost", True)
        win.after(350, lambda: win.attributes("-topmost", False))

    def label(self, parent, text, size, color, bold=False):
        return tk.Label(
            parent,
            text=text,
            font=(FONT, size, "bold" if bold else "normal"),
            anchor="w",
            fg=color,
            bg=parent["bg"],
        )

    def button(self, parent, text, cmd, bg=CARD, fg=INK, compact=False):
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            relief="flat",
            bd=0,
            font=(FONT, 9 if compact else 10, "bold"),
            fg=fg,
            bg=bg,
            activebackground=INK,
            activeforeground=BG,
            cursor="hand2",
            padx=10,
            pady=4 if compact else 7,
        )

    def switch(self, tab):
        self.current = tab
        self.query.set("")
        self.canvas.yview_moveto(0)

    def change(self, key, state):
        pos = self.canvas.yview()[0]
        try:
            self.book.change(key, state)
        except OSError:
            messagebox.showerror(
                "Sky Listener",
                "Não foi possível salvar. Verifique as permissões da pasta.",
                parent=self.win,
            )
            return
        self.draw()
        self.win.update_idletasks()
        self.canvas.yview_moveto(pos)
        self.message.config(
            text={
                "enabled": "Frase ativada.",
                "optional": "Frase devolvida às opcionais.",
                "deleted": "Frase excluída. Você pode recuperá-la em Excluídas.",
            }[state]
        )

    def draw(self):
        for child in self.rows.winfo_children():
            child.destroy()
        sets = {
            "Ativas": self.book.active,
            "Opcionais": set(self.book.items) - self.book.active - self.book.deleted,
            "Excluídas": self.book.deleted,
        }
        for name, b in self.tabs.items():
            selected = name == self.current
            b.config(
                text=f"{name}  {len(sets[name])}",
                bg=MINT if selected else CARD,
                fg=BG if selected else DIM,
            )
        info = {
            "Ativas": "As oito frases de fábrica ficam sempre ativas.",
            "Opcionais": "Ative só o que quiser. As mudanças são salvas automaticamente.",
            "Excluídas": "Recuperar devolve a frase às opcionais, sem ativá-la.",
        }
        self.message.config(text=info[self.current])
        count = 0
        term = commands.norm(self.query.get())
        for key, (group, action, phrase) in self.book.items.items():
            if key not in sets[self.current] or term not in commands.norm(
                phrase + " " + group + " " + action
            ):
                continue
            row = tk.Frame(
                self.rows, bg=CARD if count % 2 == 0 else "#1c3043", padx=13, pady=5
            )
            row.pack(fill="x")
            count += 1
            self.label(
                row, action, 9, MINT if action == "Abrir" else "#ffcb92", True
            ).pack(side="left", ipadx=2)
            text = self.label(row, phrase, 11, INK)
            text.configure(wraplength=325, justify="left")
            text.pack(side="left", padx=12, pady=4)
            if key not in commands.DEFAULTS:
                if self.current == "Excluídas":
                    self.button(
                        row,
                        "Recuperar",
                        lambda k=key: self.change(k, "optional"),
                        HOVER,
                        MINT,
                        True,
                    ).pack(side="right")
                else:
                    self.button(
                        row,
                        "Excluir",
                        lambda k=key: self.change(k, "deleted"),
                        row["bg"],
                        CORAL,
                        True,
                    ).pack(side="right")
                    on = self.current == "Ativas"
                    self.button(
                        row,
                        "Desativar" if on else "Ativar",
                        lambda k=key, v=on: self.change(
                            k, "optional" if v else "enabled"
                        ),
                        HOVER,
                        MINT,
                        True,
                    ).pack(side="right", padx=4)
            self.label(row, group, 9, DIM).pack(side="right", padx=8)
        if not count:
            self.label(
                self.rows,
                "Nenhuma frase encontrada." if term else "Nenhuma frase nesta lista.",
                11,
                DIM,
            ).pack(pady=32)
        self.canvas.yview_moveto(0)


if __name__ == "__main__":
    window = tk.Tk()
    Library(window, listener.book)
    window.mainloop()
