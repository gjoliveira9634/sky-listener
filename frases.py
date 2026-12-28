"""Local opt-in phrase library, opened from the tray."""

import sys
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
        self.requested = None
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
            "Use Sky ou Skydive em qualquer horário. As mudanças valem ao fechar a janela.",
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
        self.offer = tk.Frame(win, bg="#183d40", padx=14, pady=12)
        self.offer_title = self.label(self.offer, "", 10, MINT, True)
        self.offer_title.configure(wraplength=395, justify="left")
        self.offer_title.grid(row=0, column=0, sticky="w")
        self.label(
            self.offer, "Treino opcional com duas gravações curtas.", 10, INK
        ).grid(row=1, column=0, sticky="w")
        self.offer.columnconfigure(0, weight=1)
        self.button(self.offer, "Agora não", self.skip, HOVER, INK).grid(
            row=0, column=1, rowspan=2, padx=8
        )
        self.train_button = self.button(
            self.offer, "Treinar agora", self.train_offer, MINT, BG
        )
        self.train_button.grid(row=0, column=2, rowspan=2)
        self.body = body = tk.Frame(win, bg=CARD)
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

    def train(self, key):
        if key not in self.book.active:
            return
        try:
            if listener.listening():
                messagebox.showinfo(
                    "Sky Listener",
                    "Silencie o Skydive antes de iniciar o treino. A frase continua ativa.",
                    parent=self.win,
                )
                return
        except OSError:
            messagebox.showwarning(
                "Sky Listener",
                "Verifique o microfone e tente novamente.",
                parent=self.win,
            )
            return
        self.requested = key
        self.win.destroy()

    def train_offer(self):
        self.train(self.offer_key)

    def skip(self):
        self.offer.pack_forget()
        self.message.config(text="Frase ativa. Você pode treinar depois na aba Ativas.")

    def switch(self, tab):
        self.offer.pack_forget()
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
        self.offer.pack_forget()
        if state == "enabled":
            self.offer_key = key
            self.offer_title.config(text=f"Ativada  •  “{self.book.items[key][2]}”")
            saved = (listener.folder / (key + ".npz")).is_file()
            self.train_button.config(
                text="Treinar de novo" if saved else "Treinar agora"
            )
            self.offer.pack(before=self.body, fill="x", padx=26, pady=(14, 0))
            self.query.set("")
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
            if self.current == "Ativas":
                trained = (listener.folder / (key + ".npz")).is_file()
                self.button(
                    row,
                    "Retreinar" if trained else "Treinar",
                    lambda k=key: self.train(k),
                    HOVER,
                    MINT,
                    True,
                ).pack(side="right", padx=3)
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
    ui = Library(window, listener.book)
    window.mainloop()
    if ui.requested:
        if "--tray" in sys.argv:
            print("train:" + ui.requested, flush=True)
        else:
            import subprocess

            subprocess.run(
                [
                    sys.executable,
                    str(listener.project / "calibrar.py"),
                    "--phrase",
                    ui.requested,
                ],
                check=True,
            )
