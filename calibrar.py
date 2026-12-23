import threading
import tkinter as tk

import numpy as np

import listener as l
from listener import features, root

app = tk.Tk()
app.title("Sky Listener   •   Calibração local")
app.configure(bg="#102739")
app.attributes("-topmost", True)
app.geometry("660x360+%d+90" % max(0, (app.winfo_screenwidth() - 660) // 2))
app.resizable(False, False)


def label(text, size, color):
    w = tk.Label(
        app,
        text=text,
        font=("Segoe UI", size, "bold"),
        fg=color,
        bg="#102739",
        wraplength=615,
    )
    w.pack(pady=7)
    return w


stage = label("SKY LISTENER   /   CALIBRAÇÃO", 11, "#76e3d5")
prompt = label("Preparando o reconhecimento local…", 19, "white")
note = label("O áudio não será salvo.", 12, "#bdd1df")
box = tk.Frame(app, bg="#102739")
box.pack(pady=9)


def button(text, fn):
    w = tk.Button(
        box,
        text=text,
        command=fn,
        bg="#91efce",
        fg="#0b2233",
        font=("Segoe UI", 12, "bold"),
        relief="flat",
        padx=16,
        pady=7,
    )
    w.pack(side="left", padx=10)
    return w


def say():
    for w in (btn, again):
        w.config(state="disabled")
    note.config(
        text="FALE AGORA   •   Diga a frase uma vez e faça uma pausa.", fg="#8ef5bb"
    )
    app.update_idletasks()
    threading.Thread(target=sample, daemon=True).start()


refs = []


def phrase():
    i = len(refs)
    stage.config(
        text=f"CHAMADA {i + 1} DE 4    /    "
        + ("TONY STARK" if i < 2 else "CHAPOLIN COLORADO")
    )
    prompt.config(
        text="Acorda, criança, papai chegou!"
        if i < 2
        else "Oh! E agora, quem poderá nos defender?"
    )
    note.config(text="Clique em “Falar” e diga a frase em tom normal.", fg="#bdd1df")
    btn.config(state="normal", text="Falar", command=say)
    again.config(state="disabled")


def accept():
    refs.append(current)
    if len(refs) < 4:
        phrase()
        return
    np.savez_compressed(root / "referencias.npz", *refs)
    note.config(
        text="4 referências locais salvas. Você já pode fechar a janela.", fg="#8ef5bb"
    )
    stage.config(text="CALIBRAÇÃO CONCLUÍDA")
    prompt.config(text="Agora abra o Sky Listener.")
    btn.config(text="Fechar", command=app.destroy)
    again.config(state="disabled")
    app.after(4000, app.destroy)


def done(ref):
    global current
    current = ref
    if ref is None:
        note.config(
            text="Não consegui distinguir a frase. Tente de novo.", fg="#ffda92"
        )
        btn.config(state="normal", command=say, text="Falar")
    else:
        note.config(
            text=f"Fala detectada   •   {len(ref) * 0.04:.1f} s. Confirme se disse a frase inteira.",
            fg="#8ef5bb",
        )
        btn.config(state="normal", command=accept, text="Usar esta fala")
        again.config(state="normal")


def sample():
    try:
        chunks = []
        last = 0
        with l.sd.RawInputStream(
            samplerate=16000, channels=1, dtype="int16", blocksize=480
        ) as stream:
            for i in range(320):
                b = bytes(stream.read(480)[0])
                chunks.append(b)
                if np.std(np.frombuffer(b, np.int16)) > 160:
                    last = i
                if last and i - last >= 36 and i > 85:
                    break
        a = np.frombuffer(b"".join(chunks), np.int16).astype("f") / 32768
        ref = features(m, a)
        if ref is not None and not 22 <= len(ref) <= 140:
            ref = None
        app.after(0, done, ref)
    except Exception as ex:
        print(type(ex).__name__, flush=True)
        app.after(0, done, None)


btn = button("Falar", say)
again = button("Repetir", say)
btn.config(state="disabled")
again.config(state="disabled")
app.update()
try:
    m = l.model()
except Exception:
    from tkinter import messagebox

    messagebox.showerror(
        "Sky Listener", "Não foi possível carregar o modelo. Execute instalar.cmd."
    )
    app.destroy()
    raise
phrase()
app.mainloop()
