"""Opt-in voice training. Only confirmed pairs of features are persisted."""

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
import sys
import ctypes
import numpy as np
import sounddevice as sd
import commands
import listener as app

BG = "#101c2a"
CARD = "#192b3c"
INK = "#f1f6fb"
DIM = "#aec4d6"
MINT = "#73e5c2"
CORAL = "#ff9f84"
BLUE = "#29465d"
FONT = "Segoe UI"


class Studio:
    def __init__(self, win, phrase_key=None):
        self.win = win
        self.q = queue.Queue()
        self.stop = threading.Event()
        self.data = self.ref = self.first = self.model = None
        self.state = "loading"
        self.key = phrase_key
        self.saved = set(app.profiles)
        win.title("Sky Listener  •  Estúdio de voz")
        win.configure(bg=BG)
        style = ttk.Style(win)
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            padding=4,
            arrowsize=16,
            arrowcolor=MINT,
            background=BLUE,
            bordercolor=BLUE,
            lightcolor=BLUE,
            darkcolor=BLUE,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", CARD)],
            foreground=[("readonly", INK)],
            selectbackground=[("readonly", CARD)],
            selectforeground=[("readonly", INK)],
        )
        style.configure(
            "Vertical.TScrollbar",
            background=BLUE,
            troughcolor=CARD,
            arrowcolor=DIM,
            bordercolor=CARD,
            lightcolor=BLUE,
            darkcolor=BLUE,
        )
        win.option_add("*TCombobox*Listbox.background", CARD)
        win.option_add("*TCombobox*Listbox.foreground", INK)
        win.option_add("*TCombobox*Listbox.selectBackground", BLUE)
        win.option_add("*TCombobox*Listbox.selectForeground", MINT)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind(
            "<Escape>",
            lambda e: self.cancel() if self.state == "record" else self.close(),
        )
        top = tk.Frame(win, bg=BG)
        top.pack(fill="x", padx=26, pady=(20, 14))
        self.text(top, "SKY   /   LISTENER", 11, MINT, BG).pack(side="left")
        self.indicator = self.text(top, "●   SEM GRAVAÇÃO", 9, DIM, BG)
        self.indicator.pack(side="right")
        self.text(win, "Estúdio de voz", 23, INK, BG).pack(anchor="w", padx=24)
        sub = "A escuta do Listener está pausada. " if "--tray" in sys.argv else ""
        self.text(
            win, sub + "Treine uma frase por vez, com duas amostras.", 10, DIM, BG
        ).pack(anchor="w", padx=26, pady=(0, 18))
        body = tk.Frame(win, bg=BG)
        body.pack(fill="both", expand=True, padx=26)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="y", padx=(0, 18))
        self.filters = []
        for label, values in [
            ("ESTILO", ["Padrão", "Formais", "Cotidianas", "Memes"]),
            ("AÇÃO", ["Abrir", "Despedir"]),
        ]:
            self.text(left, label, 9, MINT, BG).pack(anchor="w", pady=(0, 5))
            c = ttk.Combobox(
                left, values=values, state="readonly", width=28, font=(FONT, 11)
            )
            c.current(0)
            c.pack(fill="x", ipady=3, pady=(0, 13))
            c.bind("<<ComboboxSelected>>", self.filter)
            self.filters.append(c)
        if phrase_key is not None:
            category, action, _ = app.book.selected()[phrase_key]
            self.filters[0].set(category)
            self.filters[1].set(action)
        lf = tk.Frame(left, bg=CARD)
        lf.pack(fill="both", expand=True)
        self.list = tk.Listbox(
            lf,
            width=38,
            height=10,
            exportselection=False,
            bg=CARD,
            fg=INK,
            selectbackground=BLUE,
            selectforeground=MINT,
            relief="flat",
            highlightthickness=0,
            font=(FONT, 10),
            activestyle="none",
        )
        scroll = ttk.Scrollbar(lf, command=self.list.yview)
        scroll.pack(side="right", fill="y")
        self.list.configure(yscrollcommand=scroll.set)
        self.list.pack(side="left", fill="both", expand=True, padx=6, pady=7)
        self.list.bind("<<ListboxSelect>>", self.select)
        right = tk.Frame(body, bg=CARD, padx=20, pady=17)
        right.pack(side="left", fill="both", expand=True)
        self.step = self.text(right, "", 10, MINT)
        self.step.pack(anchor="w")
        self.phrase = self.text(right, "", 17, INK)
        self.phrase.config(wraplength=445, height=3, justify="center")
        self.phrase.pack(fill="x", pady=(3, 0))
        self.meter = tk.Canvas(
            right, width=452, height=58, bg=CARD, highlightthickness=0
        )
        self.meter.pack(fill="x")
        self.volumes = [0] * 50
        self.note = self.text(right, "Preparando o modelo local…", 10, DIM)
        self.note.config(wraplength=435, height=2, justify="center")
        self.note.pack(fill="x", pady=6)
        row = tk.Frame(right, bg=CARD)
        row.pack(pady=5)
        self.record = self.button(row, "Gravar", self.start, True)
        self.play = self.button(row, "Ouvir", self.listen)
        self.use = self.button(row, "Usar amostra", self.accept)
        actions = tk.Frame(right, bg=CARD)
        actions.pack(pady=(8, 0))
        self.discard = self.button(actions, "Descartar", self.reset)
        self.remove = self.button(actions, "Apagar treino", self.erase)
        foot = tk.Frame(win, bg=BG)
        foot.pack(fill="x", padx=26, pady=15)
        self.text(
            foot,
            "O áudio fica na memória. Só as referências confirmadas são salvas neste PC.",
            9,
            DIM,
            BG,
        ).pack(side="left")
        self.button(foot, "Concluir", self.close)
        self.filter()
        self.lock(True)
        self.paint()
        self.worker("loaded", app.model)
        self.win.after(45, self.poll)
        win.update_idletasks()
        win.minsize(
            min(win.winfo_reqwidth(), win.winfo_screenwidth() - 40),
            min(win.winfo_reqheight(), win.winfo_screenheight() - 80),
        )
        if "--tray" in sys.argv:
            win.lift()
            win.attributes("-topmost", True)
            win.after(500, lambda: win.attributes("-topmost", False))

    def text(self, parent, text, size, color, bg=CARD):
        return tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=color,
            font=(FONT, size, "bold" if size != 10 else "normal"),
        )

    def button(self, parent, label, cmd, primary=False):
        b = tk.Button(
            parent,
            text=label,
            command=cmd,
            fg=BG if primary else INK,
            bg=MINT if primary else BLUE,
            font=(FONT, 10, "bold"),
            activebackground=INK,
            activeforeground=BG,
            disabledforeground="#879dae",
            padx=12,
            pady=7,
            bd=0,
            relief="flat",
            cursor="hand2",
        )
        b.pack(side="left" if parent["bg"] == CARD else "right", padx=4)
        return b

    def lock(self, flag):
        for c in self.filters:
            c.config(state="disabled" if flag else "readonly")
        self.list.config(state="disabled" if flag else "normal")
        for b in (self.record, self.play, self.use, self.discard, self.remove):
            b.config(state="disabled")

    def filter(self, event=None):
        self.list.config(state="normal")
        self.list.delete(0, "end")
        self.keys = [
            k
            for k, (cat, action, _) in app.book.selected().items()
            if cat == self.filters[0].get() and action == self.filters[1].get()
        ]
        for key in self.keys:
            self.list.insert(
                "end", ("✓ " if key in self.saved else "  ") + app.catalog[key][2]
            )
        if not self.keys:
            self.key = None
            self.phrase.config(text="Nenhuma frase ativa neste grupo")
            if self.model is not None:
                self.ready()
            return
        index = self.keys.index(self.key) if self.key in self.keys else 0
        self.list.selection_set(index)
        self.list.see(index)
        self.select()

    def select(self, event=None):
        if not self.list.curselection():
            return
        self.key = self.keys[self.list.curselection()[0]]
        self.phrase.config(text="“" + app.catalog[self.key][2] + "”")
        if self.state != "loading":
            self.reset()
        else:
            self.lock(True)

    def ready(self, msg=None):
        self.state = "ready"
        self.lock(self.first is not None or self.data is not None)
        self.step.config(
            text=("AMOSTRA  2 / 2" if self.first is not None else "AMOSTRA  1 / 2")
            + ("   •   TREINADA" if self.key in self.saved else "")
        )
        self.indicator.config(text="●   SEM GRAVAÇÃO", fg=DIM)
        if self.key is None:
            self.note.config(text="Ative as frases em Configurações → Frases.")
            self.step.config(text="SEM FRASES")
            return
        self.record.config(
            text="Regravar" if self.data is not None else "Gravar",
            state="normal",
            command=self.start,
            bg=MINT,
        )
        if self.data is not None:
            self.play.config(state="normal")
        if self.ref is not None:
            self.use.config(
                state="normal",
                text="Salvar treino" if self.first is not None else "Usar amostra",
            )
        else:
            self.use.config(
                text="Usar amostra" if self.first is None else "Salvar treino"
            )
        if self.first is not None or self.data is not None:
            self.discard.config(state="normal")
        elif self.key in self.saved:
            self.remove.config(state="normal")
        default = "Clique em Gravar e diga a frase. Máximo de 6 segundos."
        self.note.config(text=msg or default, fg=DIM)

    def reset(self):
        self.data = self.ref = self.first = None
        self.volumes = [0] * 50
        self.paint()
        self.ready()

    def worker(self, kind, fn):
        def run():
            try:
                self.q.put((kind, fn()))
            except Exception as ex:
                self.q.put(("error", type(ex).__name__))

        threading.Thread(target=run, daemon=True).start()

    def paint(self):
        self.meter.delete("all")
        width = max(410, self.meter.winfo_width() - 6) / 50
        for i, v in enumerate(self.volumes):
            h = 1 + min(25, int(v * 26))
            self.meter.create_line(
                3 + i * width,
                29 - h,
                3 + i * width,
                29 + h,
                width=4,
                capstyle="round",
                fill=(MINT if v > 0.02 else BLUE),
            )

    def start(self):
        self.lock(True)
        self.stop.clear()
        self.state = "record"
        self.ref = self.data = None
        self.record.config(
            text="Parar", state="normal", command=self.stop.set, bg=CORAL
        )
        self.indicator.config(text="●   GRAVANDO", fg=CORAL)
        self.note.config(text="Diga a frase uma vez. Faça uma pausa para terminar.")
        self.discard.config(state="normal", command=self.cancel)
        self.volumes = [0] * 50
        self.worker("sample", self.sample)

    def cancel(self):
        self.state = "cancel"
        self.stop.set()

    def sample(self):
        chunks = []
        heard = 0
        last = 0
        with sd.RawInputStream(
            samplerate=16000, channels=1, dtype="int16", blocksize=480
        ) as stream:
            for i in range(200):
                if self.stop.is_set():
                    break
                data, over = stream.read(480)
                if over:
                    raise RuntimeError("audio")
                chunks.append(bytes(data))
                level = float(np.std(np.frombuffer(data, np.int16)))
                if level > 135:
                    heard += 1
                    last = i
                self.q.put(("meter", (min(1.0, (level / 3900) ** 0.55), i)))
                if heard >= 9 and i - last > 28:
                    break
        self.q.put(("stopped", None))
        if heard < 8:
            return None, None
        audio = np.frombuffer(b"".join(chunks), np.int16).astype("f") / 32768
        ref = app.features(self.model, audio, 24)
        if ref is not None and not 12 <= len(ref) <= 140:
            ref = None
        return audio, ref

    def poll(self):
        while not self.q.empty():
            kind, val = self.q.get()
            if kind == "meter":
                v, i = val
                self.volumes = self.volumes[1:] + [v]
                self.paint()
                self.note.config(text=f"Gravando   •   {(i + 1) * 0.03:.1f} / 6 s")
            elif kind == "stopped":
                self.indicator.config(text="●   SEM GRAVAÇÃO", fg=DIM)
                self.note.config(text="Conferindo a amostra…")
            elif kind == "loaded":
                self.model = val
                self.reset()
            elif kind == "sample":
                self.discard.config(command=self.reset)
                if self.state == "cancel":
                    self.data = self.ref = None
                    self.ready("Tentativa descartada.")
                    continue
                self.data, self.ref = val
                if self.ref is None:
                    self.ready(
                        "Fala muito curta ou longa. Grave novamente em tom normal."
                    )
                elif (
                    self.first is not None and app.distance(self.first, self.ref) > 0.59
                ):
                    self.ref = None
                    self.ready("As falas ficaram diferentes. Repita a segunda amostra.")
                else:
                    self.ready("Ouça para conferir ou confirme a amostra.")
            elif kind == "played":
                self.ready("Prévia concluída.")
            elif kind == "error":
                if self.model is None:
                    messagebox.showerror(
                        "Modelo indisponível", "Execute instalar.cmd e tente outra vez."
                    )
                    self.win.destroy()
                    return
                self.discard.config(command=self.reset)
                self.ready("Falha de áudio. Confira o dispositivo e tente novamente.")
        self.win.after(45, self.poll)

    def listen(self):
        self.state = "play"
        self.lock(True)
        self.note.config(text="Reproduzindo a amostra local…")
        self.worker("played", lambda: sd.play(self.data, 16000, blocking=True))

    def accept(self):
        if self.first is None:
            self.first = self.ref
            self.data = self.ref = None
            self.ready("Agora repita a mesma frase em tom natural.")
            return
        if self.key in self.saved and not messagebox.askyesno(
            "Substituir treino",
            "Substituir as referências desta frase?",
            parent=self.win,
        ):
            return
        try:
            commands.save_profile(
                app.folder, self.key, (self.first, self.ref), app.catalog
            )
        except OSError:
            self.ready("Não foi possível salvar. Verifique a pasta do aplicativo.")
            return
        self.saved.add(self.key)
        self.filter()
        self.ready("Treino salvo neste computador. Clique em Concluir para usar.")

    def erase(self):
        if self.key not in self.saved or not messagebox.askyesno(
            "Apagar treino", "Excluir somente o treino desta frase?", parent=self.win
        ):
            return
        (app.folder / (self.key + ".npz")).unlink(missing_ok=True)
        self.saved.remove(self.key)
        self.filter()
        self.ready("Treino apagado. A frase continua disponível por texto.")

    def close(self):
        if (
            self.state in ("record", "cancel", "play")
            or self.data is not None
            or self.first is not None
        ):
            if not messagebox.askyesno(
                "Sair do estúdio",
                "Descartar as amostras ainda não salvas e fechar?",
                parent=self.win,
            ):
                return
        self.stop.set()
        if self.state == "play":
            sd.stop()
        self.win.destroy()


if __name__ == "__main__":
    if "--tray" not in sys.argv:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenMutexW.restype = ctypes.c_void_p
        if k.OpenMutexW(0x100000, False, "Local\\SkyListenerWakePT"):
            app.user.MessageBoxW(
                None,
                "Abra o Estúdio de voz pelo ícone do Sky Listener para pausar a escuta.",
                "Sky Listener",
                64,
            )
            sys.exit()
    win = tk.Tk()
    key = sys.argv[sys.argv.index("--phrase") + 1] if "--phrase" in sys.argv else None
    if key is not None and key not in app.book.active:
        win.withdraw()
        messagebox.showwarning(
            "Sky Listener", "Esta frase não está ativa. Verifique a lista de frases."
        )
        sys.exit(1)
    Studio(win, key)
    win.mainloop()
