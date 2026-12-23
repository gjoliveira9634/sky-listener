"""Standalone confirmation window. This process cannot change Listener settings."""

import sys
import tkinter as tk

ACCEPTED = 42
PROMPTS = {
    "factory": (
        "Restaurar configurações de fábrica?",
        "Isso apaga os treinos e referências de voz. Só os quatro cumprimentos e as quatro despedidas de fábrica ficarão ativos. As frases excluídas voltarão como opcionais.",
        "A instalação e a inicialização com o Windows serão mantidas.",
    ),
    "legacy": (
        "Apagar as referências antigas?",
        "Isso apaga as quatro referências de voz antigas deste computador.",
        "Os treinos individuais do Estúdio de voz serão mantidos.",
    ),
}


def ask(kind):
    title, detail, kept = PROMPTS[kind]
    win = tk.Tk()
    win.withdraw()
    win.title("Sky Listener")
    win.resizable(False, False)
    win.configure(bg="#101c2a")
    result = 0

    def cancel(event=None):
        win.destroy()

    def accept():
        nonlocal result
        result = ACCEPTED
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", cancel)
    win.bind("<Escape>", cancel)
    win.bind("<Return>", cancel)
    win.bind("<KP_Enter>", cancel)
    frame = tk.Frame(win, bg="#101c2a", padx=24, pady=22)
    frame.pack()

    def line(text, size, color, margin, bold=False):
        tk.Label(
            frame,
            text=text,
            wraplength=425,
            justify="left",
            bg="#101c2a",
            fg=color,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        ).pack(anchor="w", pady=(0, margin))

    line("SKY LISTENER", 9, "#73e5c2", 9, True)
    line(title, 15, "white", 12, True)
    line(detail, 11, "#d6e5f2", 7)
    line(kept, 10, "#bbccde", 12)
    line("Não será possível desfazer.", 10, "#ffae94", 18, True)
    buttons = tk.Frame(frame, bg="#101c2a")
    buttons.pack(fill="x")

    def button(label, action, bg, fg):
        b = tk.Button(
            buttons,
            text=label,
            command=action,
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg=fg,
            activebackground="#ffffff",
            activeforeground="#101c2a",
            width=12,
            pady=7,
            relief="flat",
            cursor="hand2",
            highlightthickness=1,
        )
        b.pack(side="right", padx=(10, 0))
        return b

    no = button("Não", cancel, "#73e5c2", "#101c2a")
    button("Sim", accept, "#36485b", "#ffffff")
    win.update_idletasks()
    x = max(0, (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2)
    y = max(0, (win.winfo_screenheight() - win.winfo_reqheight()) // 2)
    win.geometry(f"+{x}+{y}")
    win.deiconify()
    win.lift()
    win.attributes("-topmost", True)
    win.after(250, lambda: win.attributes("-topmost", False))
    no.focus_set()
    win.mainloop()
    return result


if __name__ == "__main__":
    sys.exit(ask(sys.argv[1]))
