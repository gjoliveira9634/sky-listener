"""Local Portuguese wake phrases and Windows integration for Skydive."""

import ctypes
from contextlib import closing
import subprocess
import commands
import os
import queue
import re
import sys
import threading
import time
import unicodedata
import uuid
from collections import deque
from ctypes import wintypes
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
if sys.stdout is None:
    sys.stdout = sys.stderr


import comtypes
import numpy as np
import psutil
import pystray
import sounddevice as sd
import webrtcvad
from comtypes import (
    CLSCTX_ALL,
    IUnknown,
    COMMETHOD,
    GUID,
    HRESULT,
    CoCreateInstance,
    CLSCTX_INPROC_SERVER,
)
from faster_whisper import WhisperModel
from PIL import Image, ImageDraw
from pycaw.pycaw import AudioSession, IAudioSessionControl2, IAudioSessionManager2
from pycaw.pycaw import AudioUtilities as A

project = Path(__file__).resolve().parent
root = project / ".local"
root.mkdir(exist_ok=True)


def activate():
    import subprocess

    subprocess.Popen(
        [
            str(Path(os.environ["WINDIR"]) / "explorer.exe"),
            r"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!Skydive",
        ]
    )


def active():
    dev = A.GetMicrophone()
    mgr = dev.Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None).QueryInterface(
        IAudioSessionManager2
    )
    enum = mgr.GetSessionEnumerator()
    names = []
    for i in range(enum.GetCount()):
        sess = AudioSession(enum.GetSession(i).QueryInterface(IAudioSessionControl2))
        if sess.State == 1 and sess.Process:
            names.append(sess.Process.name())
    return names


user = ctypes.WinDLL("user32", use_last_error=True)
user.GetForegroundWindow.restype = wintypes.HWND
user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]


def sky_front():
    return sky_handle(user.GetForegroundWindow())


def sky_handle(h):
    if not h:
        return None
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(h, ctypes.byref(pid))
    title = ctypes.create_unicode_buffer(128)
    user.GetWindowTextW(h, title, 128)
    try:
        return (
            h
            if title.value.lower() == "skydive"
            and psutil.Process(pid.value)
            .exe()
            .lower()
            .endswith(r"\app\resources\skydive\skydive.exe")
            else None
        )
    except (psutil.Error, ValueError):
        return None


def listening():
    return "skydive.exe" in [n.lower() for n in active()]


def integrity(pid):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(k.OpenProcess(0x1000, False, pid))
    token = wintypes.HANDLE()
    try:
        if not handle or not a.OpenProcessToken(handle, 8, ctypes.byref(token)):
            return None
        buf = ctypes.create_string_buffer(256)
        length = wintypes.DWORD()
        if not a.GetTokenInformation(token, 25, buf, len(buf), ctypes.byref(length)):
            return None
        sid = ctypes.c_void_p.from_buffer(buf)
        a.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
        a.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
        return a.GetSidSubAuthority(sid, a.GetSidSubAuthorityCount(sid)[0] - 1)[0]
    finally:
        if token:
            k.CloseHandle(token)
        if handle:
            k.CloseHandle(handle)


def can_send(h):
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(h, ctypes.byref(pid))
    src, dst = integrity(os.getpid()), integrity(pid.value)
    return src is not None and dst is not None and src >= dst


def chord(h):
    if (
        not h
        or sky_front() != h
        or any(user.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18, 91, 92, 68))
    ):
        return False

    class K(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.c_ulonglong),
            ("vk", wintypes.WORD),
            ("scan", wintypes.WORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("extra", ctypes.c_size_t),
            ("padding", ctypes.c_ulonglong),
        ]

    keys = (K * 4)(K(1, 17, 29), K(1, 68, 32), K(1, 68, 32, 2), K(1, 17, 29, 2))
    if sky_front() != h:
        return False
    return user.SendInput(4, keys, ctypes.sizeof(K)) == 4


class VoiceKey:
    def __init__(self):
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateEventW.restype = wintypes.HANDLE
        self.k.CreateEventW.argtypes = [
            ctypes.c_void_p,
            wintypes.BOOL,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        self.nonce = uuid.uuid4().hex
        prefix = "Local\\SkyListener-" + self.nonce
        self.ready, self.call, self.ack, self.hide, self.restore, self.voice = [
            wintypes.HANDLE(
                self.k.CreateEventW(None, n == "ready", False, prefix + "-" + n)
            )
            for n in ("ready", "call", "ack", "hide", "restore", "voice")
        ]
        self.gate = threading.Lock()

    def enabled(self):
        return self.k.WaitForSingleObject(self.ready, 0) == 0

    def authorize(self):
        if self.enabled() or not self.gate.acquire(False):
            return
        try:
            report("Atalho de voz", "Aguardando confirmação do Windows")
            shell = ctypes.WinDLL("shell32").ShellExecuteW
            shell.restype = ctypes.c_ssize_t
            result = shell(
                None,
                "runas",
                str(project / "SkyListener.exe"),
                str(os.getpid()) + " " + self.nonce,
                str(project),
                0,
            )
            if result > 32 and self.k.WaitForSingleObject(self.ready, 5000) == 0:
                report("Atalho de voz", "Autorizado nesta sessão")
            else:
                report("Atalho de voz", "Não autorizado • Ctrl+D manual")
        finally:
            self.gate.release()

    def voice_control(self):
        if not self.enabled():
            return False
        self.k.ResetEvent(self.ack)
        self.k.SetEvent(self.voice)
        return self.k.WaitForSingleObject(self.ack, 2400) == 0

    def window(self, hide):
        if not self.enabled():
            return False
        self.k.ResetEvent(self.ack)
        self.k.SetEvent(self.hide if hide else self.restore)
        return self.k.WaitForSingleObject(self.ack, 1300) == 0

    def send(self, h):
        if not self.enabled() or sky_front() != h:
            return False
        self.k.ResetEvent(self.ack)
        self.k.SetEvent(self.call)
        return self.k.WaitForSingleObject(self.ack, 1300) == 0


voice_key = VoiceKey()


def authorize():
    threading.Thread(target=voice_key.authorize, daemon=True).start()


# The close path never submits text, clears a draft or sends Escape.
def composer(minimized=False):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(h, unused):
        if not user.IsWindowVisible(h) or bool(user.IsIconic(h)) != minimized:
            return True
        cls = ctypes.create_unicode_buffer(128)
        user.GetClassNameW(h, cls, 128)
        if cls.value == "WinUIDesktopWin32WindowClass" and sky_handle(h):
            found.append(h)
        return True

    user.EnumWindows(visit, 0)
    return found[0] if len(found) == 1 else None


def overlays(h):
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(h, ctypes.byref(pid))
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(w, unused):
        if user.IsWindowVisible(w):
            other = wintypes.DWORD()
            user.GetWindowThreadProcessId(w, ctypes.byref(other))
            cls = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(w, cls, 128)
            if other.value == pid.value and cls.value == "OpenAI.Skydive.Overlay":
                found.append(w)
        return True

    user.EnumWindows(visit, 0)
    return found


def window_change(h, hide):
    if not h or composer(not hide) != h:
        return False
    if can_send(h):
        if hide and len(overlays(h)) > 1:
            return False
        user.ShowWindowAsync(wintypes.HWND(h), 0 if hide else 9)
        if hide:
            for w in overlays(h):
                user.ShowWindowAsync(wintypes.HWND(w), 0)
    elif not voice_key.window(hide):
        return False
    for _ in range(20):
        time.sleep(0.05)
        if not composer(not hide) and (not hide or not overlays(h)):
            return True
    return False


class TaskbarList(IUnknown):
    _iid_ = GUID("{56FDF342-FD6D-11D0-958A-006097C9A090}")
    _methods_ = [
        COMMETHOD([], HRESULT, "HrInit"),
        COMMETHOD([], HRESULT, "AddTab", (["in"], wintypes.HWND, "hwnd")),
        COMMETHOD([], HRESULT, "DeleteTab", (["in"], wintypes.HWND, "hwnd")),
    ]


def set_button(hwnd, visible):
    bar = CoCreateInstance(
        GUID("{56FDF344-FD6D-11D0-958A-006097C9A090}"),
        interface=TaskbarList,
        clsctx=CLSCTX_INPROC_SERVER,
    )
    bar.HrInit()
    (bar.AddTab if visible else bar.DeleteTab)(hwnd)


def taskbar_handle():
    # A separate, minimized proxy provides the Skydive taskbar button.
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(h, unused):
        cls = ctypes.create_unicode_buffer(128)
        user.GetClassNameW(h, cls, len(cls))
        if (
            cls.value.startswith("OpenAI.Skydive.Taskbar.")
            and user.IsWindowVisible(h)
            and user.IsIconic(h)
            and sky_handle(h)
        ):
            found.append(h)
        return True

    user.EnumWindows(visit, 0)
    return found[0] if len(found) == 1 else None


button_lock = threading.Lock()
hidden_button = None


def taskbar_visible(visible):
    global hidden_button
    with button_lock:
        if visible and hidden_button is None:
            return
        try:
            h = taskbar_handle()
            if not h or (visible and h != hidden_button):
                hidden_button = None
                return
            if not visible and (stop.is_set() or composer() or listening()):
                return
            set_button(h, visible)
            hidden_button = None if visible else h
            report(
                "Barra de tarefas", "Botão restaurado" if visible else "Botão oculto"
            )
        except Exception as exc:
            report("Barra de tarefas", "Sem alteração • " + type(exc).__name__)


def track_reopening():
    # Cover manual activation from Start or a shortcut while the Listener is idle.
    comtypes.CoInitialize()
    try:
        while not stop.wait(1):
            if hidden_button is not None and not busy.locked():
                try:
                    if composer() or not user.IsWindow(wintypes.HWND(hidden_button)):
                        taskbar_visible(True)
                except Exception as exc:
                    report("Barra de tarefas", type(exc).__name__)
    finally:
        comtypes.CoUninitialize()


def show_composer():
    taskbar_visible(True)
    h = composer(True)
    if h:
        window_change(h, False)
    if not composer() or not sky_front():
        activate()


def dismiss():
    h = composer()
    if not h and listening():
        show_composer()
        for _ in range(25):
            time.sleep(0.05)
            h = composer()
            if h:
                break
    if not h:
        return (
            "Caixa já recolhida"
            if not listening()
            else "Voz ativa • verifique o Skydive"
        )
    if listening():
        if sky_front() != h:
            acted = voice_key.voice_control()
            report("Controle de voz", "Acionado" if acted else "Não disponível")
            if not acted:
                activate()
            for _ in range(16):
                time.sleep(0.08)
                if not listening() or sky_front() == h:
                    break
            if acted:
                time.sleep(0.35)
        if listening():
            if sky_front() != h or stop.is_set():
                return "Sem foco • microfone não confirmado"
            if not (chord(h) if can_send(h) else voice_key.send(h)):
                return "Não foi possível silenciar • use Ctrl+D"
            for _ in range(28):
                time.sleep(0.1)
                if not listening():
                    break
            if listening():
                return "Microfone ainda ativo • use Ctrl+D"
    # The composer can disappear independently while the voice control is closing.
    h = composer()
    if h:
        window_change(h, True)
    time.sleep(0.15)
    remaining = composer()
    if h and (remaining or overlays(h)):
        # Allow an in-flight animation to finish before retrying the same window.
        for _ in range(8):
            if not remaining and not overlays(h):
                break
            time.sleep(0.075)
            remaining = composer()
        if remaining == h and not listening() and not stop.is_set():
            window_change(h, True)
            time.sleep(0.15)
            remaining = composer()
    if listening():
        return "Voz ainda ativa • use Ctrl+D"
    if h and not remaining and overlays(h):
        activate()
        return "Sobreposição ainda ativa • caixa restaurada"
    return "Caixa recolhida" if not remaining else "A caixa continua aberta"


def warn_action(message):
    # Only the capture loop owns the microphone indicator.
    report("Último aviso", message)
    try:
        icon.notify(message, "Sky Listener • Skydive")
    except Exception:
        pass


def farewell():
    global last
    if not busy.acquire(False):
        return
    initialized = False
    try:
        comtypes.CoInitialize()
        initialized = True
        state = dismiss()
        report("Despedida", state)
        report("Skydive", state)
        ok = state in ("Caixa recolhida", "Caixa já recolhida")
        if ok:
            taskbar_visible(False)
        else:
            warn_action(state)
    except Exception as exc:
        report("Despedida", type(exc).__name__)
        warn_action(
            "Não foi possível confirmar a saída. Confira o microfone do Skydive."
        )
    finally:
        last = time.monotonic() - 0.5
        busy.release()
        if initialized:
            comtypes.CoUninitialize()


def open_voice():
    taskbar_visible(True)
    if listening():
        if composer(True):
            show_composer()
        return "Voz já ativa"
    show_composer()
    for i in range(45):
        time.sleep(0.1)
        h = sky_front()
        if h:
            break
    if not h:
        return "Skydive sem foco • use Ctrl+D"
    direct = can_send(h)
    if not direct and not voice_key.enabled():
        return "Atalho sem permissão • use Ctrl+D"
    time.sleep(0.45)
    if listening():
        return "Voz já ativa"
    if stop.is_set():
        return "Encerrado"
    if not (chord(h) if direct else voice_key.send(h)):
        return "Ctrl+D não enviado • use Ctrl+D"
    for i in range(50):
        time.sleep(0.10)
        if listening():
            return "Microfone do Skydive ativo"
    return "Voz não confirmada • use Ctrl+D"


class ShortWhisper(WhisperModel):
    # The detector caps recordings at six seconds. Omit only silent padding.
    def encode(self, features):
        return super().encode(np.ascontiguousarray(features[..., :850]))


def model():
    return ShortWhisper(
        str(root / "model"),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        local_files_only=True,
    )


CALLS = {
    "Magia": ("eu lhe invoco", "eu te invoco", "apareça", "abra o portal", "revele-se"),
    "Aventura": (
        "ao resgate",
        "temos uma missão",
        "hora de decolar",
        "ligue os motores",
        "assuma o comando",
    ),
    "Espetáculo": (
        "é hora do show",
        "entre em cena",
        "o palco é seu",
        "faça sua mágica",
    ),
    "Cotidiano": (
        "cadê você",
        "acorde",
        "saia da toca",
        "o café está pronto",
        "bora trabalhar",
        "chega de férias",
    ),
}


normalize = commands.canonical

POP = [
    ("Homem de Ferro", "Acorda, criança, papai chegou!"),
    ("Chapolin Colorado", "Oh! E agora, quem poderá me defender?"),
    ("Chapolin Colorado", "Oh! E agora, quem poderá nos defender?"),
    ("Chapolin Colorado", "Não contavam com a minha astúcia!"),
    ("He-Man", "Pelos poderes de Grayskull!"),
    ("He-Man", "Eu tenho a força!"),
    ("Star Wars", "Que a Força esteja com você!"),
    ("Star Trek", "Vida longa e próspera!"),
    ("Toy Story", "Ao infinito e além!"),
    ("Os Vingadores", "Vingadores, avante!"),
    ("Pokémon", "Skydive, eu escolho você!"),
    ("Dragon Ball Z", "É mais de oito mil!"),
    ("Caverna do Dragão", "Mestre dos Magos, apareça!"),
    ("O Senhor dos Anéis", "Você não vai passar!"),
    ("Batman", "Ativar o bat-sinal!"),
    ("Matrix", "Sky, tome a pílula vermelha!"),
    ("De Volta para o Futuro", "Sky, ligue o capacitor de fluxo!"),
    ("Harry Potter", "Accio, Skydive!"),
    ("Mortal Kombat", "Sky, escolha seu lutador!"),
    ("Meme brasileiro", "Sky, chama o adulto responsável!"),
]
catalog = commands.catalog(CALLS, POP)
folder = root / "profiles"
pop_flag = root / "pop-desativado"
book = commands.PhraseBook(catalog, root / "frases.json")
profiles = commands.load_profiles(folder, book.selected())
legacy_keys = ("pop_" + commands.norm(POP[0][1]), "pop_" + commands.norm(POP[2][1]))


def reload_phrases():
    global profiles, refs
    book.reload()
    profiles = commands.load_profiles(folder, book.selected())
    refs = load_refs()
    report_profiles()


def matches(text):
    return book.classify(text) == "chamada"


def show_calls():
    os.startfile(str(project / "Chamadas.txt"))


def guide():
    lines = [
        "SKY LISTENER   /   Guia de frases",
        "",
        "DE FÁBRICA   •   Diga Sky ou Skydive no fim da frase.",
        "",
        "Abrir                          Despedir",
    ]
    for greeting, bye in zip(commands.GREETINGS, commands.GOODBYES):
        lines.append(f"{greeting + ', Sky':<31}{bye}, Sky")
    lines.extend(
        [
            "",
            "Os quatro cumprimentos abrem a voz em qualquer horário. As quatro despedidas funcionam em qualquer sessão.",
            "As demais frases começam desligadas. Use Configurações → Frases para ativar, desativar, excluir ou recuperar uma frase.",
            "As frases abaixo são exemplos disponíveis. Consulte a aba Ativas para ver sua seleção atual.",
        ]
    )
    for cat in ("Formais", "Cotidianas", "Memes"):
        lines.extend(["", cat.upper() + "   /   OPCIONAIS"])
        for action in ("Abrir", "Despedir"):
            lines.extend(["", "  " + action])
            lines.extend(
                "    " + phrase
                for kind, act, phrase in catalog.values()
                if kind == cat and act == action
            )
    return "\n".join(lines) + "\n"


class Detector:
    def __init__(self):
        self.vad = webrtcvad.Vad(1)
        self.reset()

    def reset(self):
        self.buf = deque(maxlen=16)
        self.active = False
        self.votes = deque(maxlen=6)
        self.silence = 0

    def push(self, b):
        peak = int(np.abs(np.frombuffer(b, np.int16).astype(np.int32)).max())
        voice = self.vad.is_speech(b, 16000) and peak > 65
        self.buf.append(b)
        self.votes.append(voice)
        if not self.active:
            if sum(self.votes) >= 3:
                self.active = True
                self.buf = deque(self.buf, maxlen=200)
            return
        self.silence = 0 if voice else self.silence + 1
        if self.silence >= 13 or len(self.buf) == 200:
            data = b"".join(self.buf)
            tail = (
                list(self.buf)[-65:]
                if len(self.buf) == 200 and self.silence < 13
                else []
            )
            self.reset()
            if tail:
                self.buf = deque(tail, maxlen=200)
                self.active = True
            return data


def bounds(a):
    length = len(a) // 320
    vol = np.sqrt(np.mean(a[: length * 320].reshape(-1, 320) ** 2, axis=1))
    use = np.flatnonzero(vol > max(0.002, min(0.028, np.percentile(vol, 93) * 0.10)))
    if len(use) < 16:
        return 0, 0
    return max(0, int(use[0]) - 2), min(length, int(use[-1]) + 3)


def features(m, a, minimum=38):
    first, last = bounds(a)
    if last - first < minimum:
        return None
    x = a[first * 320 : last * 320]
    x = (x - x.mean()) / max(0.001, float(abs(x).max()))
    x = np.pad(x, (4800, 8000)).astype("f")
    f = m.feature_extractor(x)
    y = np.asarray(m.encode(f))[0, 15 : 15 + last - first].copy()
    mel = f[:, 30 : 30 + 2 * len(y)].reshape(80, -1, 2).mean(2)
    mfcc = (
        np.cos((np.arange(80) + 0.5) * np.arange(1, 18)[:, None] * np.pi / 80) @ mel
    ).T

    def unit(z):
        z = z - z.mean(0)
        z = z[: len(z) // 2 * 2].reshape(len(z) // 2, 2, -1).mean(1)
        return z / np.maximum(1e-6, np.linalg.norm(z, axis=1, keepdims=True))

    return np.hstack([unit(y) * 0.8, unit(mfcc) * 0.6]).astype("f")


def distance(a, b):
    if a is None or b is None:
        return 2.0
    n, k = len(a), len(b)
    if min(n, k) < 0.56 * max(n, k):
        return 2.0
    cost = 1 - np.einsum("ik,jk->ij", a, b)
    prev = [0.0] + [1000.0] * k
    for i in range(n):
        row = [1000.0] * (k + 1)
        for j in range(
            max(0, int(k * (i / n - 0.28))), min(k, int(k * (i / n + 0.28)) + 1)
        ):
            row[j + 1] = float(cost[i, j]) + min(
                prev[j], prev[j + 1] + 0.09, row[j] + 0.09
            )
        prev = row
    return 2 * prev[-1] / (n + k)


references_path = root / "referencias.npz"


def load_refs():
    try:
        with np.load(references_path, allow_pickle=False) as saved:
            result = tuple(saved["arr_" + str(i)] for i in range(4))
        if all(
            a.ndim == 2
            and 22 <= len(a) <= 140
            and a.shape[1] == 785
            and np.isfinite(a).all()
            for a in result
        ):
            return result
    except (ValueError, KeyError, OSError):
        pass
    return ()


refs = load_refs()


def forget_refs(icon, item):
    return request_confirmation(icon, "legacy")


def remove_legacy():
    global refs, generation
    references_path.unlink(missing_ok=True)
    refs = ()
    generation += 1
    report_profiles()


def reference_hit(r, bank, active=None):
    for i in (0, 2):
        if active is not None and legacy_keys[i // 2] not in active:
            continue
        d1 = distance(r, bank[i])
        if d1 > 0.59:
            continue
        d2 = distance(r, bank[i + 1])
        if max(d1, d2) < 0.59 and (d1 + d2) / 2 < (0.515 if i == 0 else 0.535):
            return True
    return False


def detect(m, data, memory=None, token=0, stamp=0):
    a = np.frombuffer(data, np.int16).astype("f") / 32768
    peak = float(np.max(np.abs(a)))
    if peak < 0.006:
        return "fraco"
    a = np.clip((a - a.mean()) * min(12, 0.92 / peak), -1, 1)
    a = np.pad(a, (0, 6240))

    def read(audio, boost):
        segments, _ = m.transcribe(
            audio,
            language="pt",
            beam_size=2,
            temperature=0,
            without_timestamps=True,
            condition_on_previous_text=False,
            max_new_tokens=40,
            hotwords=boost,
            no_speech_threshold=None,
        )
        return normalize(
            " ".join(
                s.text
                for s in segments
                if s.avg_logprob > -1.55 and s.no_speech_prob < 0.93
            )
        )

    t = read(a, "Sky, Skydive")
    prev = ""
    if memory is not None:
        if memory and memory[0] == token and 0 <= stamp - memory[1] < 4:
            prev = memory[2]
        memory.clear()

    def route(text):
        if not text:
            return None
        if prev:
            joined = book.classify(prev + text)
            if joined:
                return joined
        return book.classify(text)

    result = route(t)
    if result:
        return result
    # A disabled phrase cannot trigger a retry, legacy match or stored voice profile.
    negative = re.search(
        "nao|nunca|pareceu|parecia|parecer|inform|ajudar|disse|falei|digite|repita|escrev",
        t,
    )
    old = bool(refs and any(k in book.active for k in legacy_keys))
    if not negative and (profiles or old) and peak > 0.012:
        first, final = bounds(a[:-6240])
        if 24 <= final - first <= 280:
            r = features(m, a[:-6240], 24)
            if profiles:
                action = commands.closest(r, profiles, book.selected(), distance)
                if action:
                    return "despedida" if action == "Despedir" else "acustica"
            if old and reference_hit(r, refs, book.active):
                return "acustica"
    if len(a) > 18000 and peak > 0.015 and not negative and t not in book.prefixes:
        second = read(np.pad(a, (0, 9600)), None)
        result = route(second)
        if result:
            return result
        if second in book.prefixes:
            t = second
    if memory is not None:
        prefix = prev + t if prev and prev + t in book.prefixes else t
        if prefix in book.prefixes:
            memory[:] = [token, stamp, prefix]
            return "parcial"
    return "outra" if t else "incerta"


def picture(color):
    im = Image.new("RGBA", (64, 64))
    d = ImageDraw.Draw(im)
    d.ellipse((1, 1, 62, 62), fill=color)
    if color == "#687681":
        for x in (19, 36):
            d.rounded_rectangle((x, 16, x + 9, 48), 3, fill="white")
        return im
    d.rounded_rectangle((25, 11, 39, 37), 7, fill="white")
    d.arc((18, 17, 46, 44), 0, 180, fill="white", width=4)
    d.line((32, 43, 32, 51), fill="white", width=4)
    d.line((24, 51, 40, 51), fill="white", width=4)
    return im


studio_lock = threading.Lock()
editing_phrases = threading.Event()
status_lock = threading.Lock()
report_lock = threading.Lock()
mic_free = threading.Event()
mic_free.set()
restart_audio = threading.Event()
stop = threading.Event()
paused = False
generation = 0
jobs = queue.Queue(2)
last = 0


def status(msg, col="#086483"):
    # The tray backend creates and releases native handles on every icon change.
    with status_lock:
        if paused and (not studio_lock.locked() or editing_phrases.is_set()):
            msg, col = "Pausado • Clique para retomar", "#687681"
        try:
            icon.title = "Sky Listener • " + msg
            icon.icon = picture(col)
        except OSError as exc:
            report("Ícone", error_detail(exc))
        try:
            (root / "estado.txt").write_text(msg, encoding="utf8")
        except OSError:
            pass


def toggle(icon, item):
    global paused, generation
    if studio_lock.locked() and not editing_phrases.is_set():
        return
    paused = not paused
    generation += 1
    restart_audio.set()
    status("Retomando escuta…")


def close(icon, item):
    stop.set()
    taskbar_visible(True)
    restart_audio.set()
    icon.stop()


busy = threading.Lock()
opening = threading.Event()
last_open_start = 0.0
REPEAT_DELAY = 1.2


def timely_goodbye(stamp, now):
    return 0 <= now - stamp < 6 and stamp > last_open_start


stats = {
    "Entrada": "Aguardando",
    "Último trecho": "Nenhum",
    "Última chamada": "Nenhuma",
    "Skydive": "Sem teste",
}


def error_detail(exc):
    code = (
        getattr(exc, "winerror", None)
        or getattr(exc, "errno", None)
        or getattr(exc, "returncode", None)
    )
    return type(exc).__name__ + (f" • código {code}" if code is not None else "")


def report(field, value):
    with report_lock:
        write_report(field, value)


def write_report(field, value):
    stats[field] = time.strftime("%H:%M:%S") + "  " + value
    try:
        (root / "Diagnostico.txt").write_text(
            "Sky Listener   |   Diagnóstico local\n\n"
            + "\n".join(k + "   " + v for k, v in stats.copy().items())
            + "\n\nSe a chamada foi aceita mas o microfone não iniciou, use Ctrl+D com o Skydive em foco.\n",
            encoding="utf-8-sig",
        )
    except OSError:
        pass


def run_panel(panel, phrase_key=None):
    args = [sys.executable, str(project / panel), "--tray"]
    if phrase_key is not None:
        args.extend(["--phrase", phrase_key])
    for attempt in range(2):
        try:
            proc = subprocess.run(
                args,
                cwd=project,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if panel == "frases.py" else subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            if panel == "frases.py" and proc and isinstance(proc.stdout, bytes):
                for line in proc.stdout.splitlines():
                    if line.startswith(b"train:"):
                        return line[6:].decode("ascii")
            return None
        except OSError:
            if attempt or stop.wait(0.3):
                raise


def enrollment(panel="calibrar.py"):
    global paused, generation
    if not studio_lock.acquire(False):
        return
    prior = paused
    recording = False
    title = "Lista de frases" if panel == "frases.py" else "Estúdio de voz"
    step = "abrir janela"
    try:
        key = None
        if panel == "frases.py":
            editing_phrases.set()
            key = run_panel(panel)
            step = "recarregar seleção"
            reload_phrases()
            generation += 1
            report(title, "Seleção atualizada")
            if not key or key not in book.active:
                return
            editing_phrases.clear()
            prior = paused
        title = "Estúdio de voz"
        step = "verificar entrada"
        if busy.locked() or listening():
            icon.notify(
                "Silencie o Skydive e escolha Treinar na aba Ativas.", "Sky Listener"
            )
            return
        recording = True
        paused = True
        generation += 1
        restart_audio.set()
        if not mic_free.wait(3):
            icon.notify(
                "Não foi possível liberar o microfone. Tente de novo.", "Sky Listener"
            )
            return
        status("Estúdio de voz • escuta pausada", "#566977")
        step = "abrir janela"
        run_panel("calibrar.py", key)
        step = "recarregar seleção"
        reload_phrases()
        generation += 1
        report(title, "Seleção atualizada")
    except Exception as exc:
        report(title, step + " • " + error_detail(exc))
        icon.notify(
            f"{title} • falha ao {step}. Tente novamente. Consulte Ver diagnóstico.",
            "Sky Listener",
        )
    finally:
        if recording:
            generation += 1
            paused = prior
        editing_phrases.clear()
        studio_lock.release()
        icon.update_menu()


def open_panel(panel):
    def run():
        comtypes.CoInitialize()
        try:
            enrollment(panel)
        finally:
            comtypes.CoUninitialize()

    threading.Thread(target=run, daemon=True).start()


def open_studio():
    open_panel("calibrar.py")


def manage_phrases():
    open_panel("frases.py")


def report_profiles():
    report(
        "Referências",
        f"{len(profiles)} frases treinadas • {len(refs)} amostras anteriores",
    )
    n = sum(1 for k in book.active if catalog[k][1] == "Abrir")
    report("Frases", f"{n} chamadas • {len(book.active) - n} despedidas")


def test_voice():
    threading.Thread(target=launch, args=("Teste manual",), daemon=True).start()


def diagnostic():
    os.startfile(str(root / "Diagnostico.txt"))


def launch(origin="Voz", timing=None):
    global last, last_open_start
    if not busy.acquire(False):
        return
    initialized = False
    try:
        comtypes.CoInitialize()
        initialized = True
        last_open_start = time.monotonic()
        opening.set()
        report("Última chamada", origin)
        report("Skydive", "Abrindo…")
        begin = time.monotonic()
        if timing:
            end, stamp, started = timing
            report(
                "Até reconhecer", f"{begin - end:.2f} s desde a última fala detectada"
            )
        result = open_voice()
        finish = time.monotonic()
        report("Skydive", result)
        if timing and result == "Microfone do Skydive ativo":
            end, stamp, started = timing
            report(
                "Tempo estimado",
                f"{finish - end:.2f} s desde a última fala detectada • pausa {stamp - end:.2f} s • fila {started - stamp:.2f} s • reconhecimento {begin - started:.2f} s • abertura e microfone {finish - begin:.2f} s",
            )
        if result not in ("Voz já ativa", "Microfone do Skydive ativo"):
            warn_action(result)
    except Exception as e:
        report("Skydive", type(e).__name__)
        warn_action("Falha ao ativar a voz do Skydive. Tente novamente.")
    finally:
        last = time.monotonic()
        opening.clear()
        busy.release()
        if initialized:
            comtypes.CoUninitialize()


# Keep the recognizer independent from Windows UI and COM waits.
actions = queue.Queue(maxsize=2)


def action_loop():
    while not stop.is_set():
        try:
            token, result, end, stamp, started = actions.get(timeout=0.5)
        except queue.Empty:
            continue
        try:
            if token != generation or paused or stop.is_set():
                continue
            if result == "despedida":
                while (
                    opening.is_set()
                    and time.monotonic() - stamp < 6
                    and not stop.wait(0.05)
                ):
                    pass
                if (
                    token == generation
                    and not paused
                    and not stop.is_set()
                    and timely_goodbye(stamp, time.monotonic())
                ):
                    farewell()
            elif stamp - last > REPEAT_DELAY and time.monotonic() - stamp < 6:
                launch(
                    "Chamada por referência acústica"
                    if result == "acustica"
                    else "Frase reconhecida no microfone",
                    (end, stamp, started),
                )
        except Exception as exc:
            report("Erro de controle", type(exc).__name__)
        finally:
            actions.task_done()


def decode(m):
    memory = []
    while not stop.is_set():
        try:
            token, stamp, end, data = jobs.get(timeout=1)
        except queue.Empty:
            if memory and time.monotonic() - memory[1] > 4:
                memory.clear()
            continue
        if token != generation or paused or time.monotonic() - stamp > 6:
            continue
        try:
            started = time.monotonic()
            result = detect(m, data, memory, token, stamp)
            if token != generation or paused or stop.is_set():
                continue
            report(
                "Último trecho",
                {
                    "despedida": "Despedida reconhecida",
                    "acustica": "Referência acústica reconhecida",
                    "desativada": "Frase opcional desativada",
                    "chamada": "Chamada completa",
                    "parcial": "Nome com frase diferente",
                    "outra": "Não corresponde",
                    "fraco": "Volume baixo",
                    "incerta": "Fala incerta",
                }.get(result, result),
            )
            if result in ("despedida", "chamada", "acustica"):
                memory.clear()
                try:
                    actions.put_nowait((token, result, end, stamp, started))
                except queue.Full:
                    report("Último aviso", "Skydive ocupado • repita a frase")
        except Exception as e:
            report("Último trecho", "Erro " + type(e).__name__)
        finally:
            del data


def refresh_inputs():
    """Refresh the cached PortAudio device list only after closing the previous stream."""
    # sounddevice 0.5.6 has no public refresh function. Only capture owns streams here.
    if sd._initialized:
        sd._terminate()
    sd._initialize()


def input_options():
    for api in sd.query_hostapis():
        if api["name"] == "Windows WASAPI" and api["default_input_device"] >= 0:
            yield {
                "device": api["default_input_device"],
                "extra_settings": sd.WasapiSettings(auto_convert=True),
            }
    yield {}


def microphone():
    """Yield frames from the Windows default input. Keep blocking reads out of the control loop."""
    for options in input_options():
        frames = queue.Queue(maxsize=20)
        dropped = False

        def receive(data, count, clock, flags):
            nonlocal dropped
            try:
                frames.put_nowait((bytes(data), bool(flags.input_overflow) or dropped))
                dropped = False
            except queue.Full:
                dropped = True

        started = False
        try:
            with sd.RawInputStream(
                samplerate=16000,
                channels=1,
                dtype="int16",
                blocksize=480,
                callback=receive,
                **options,
            ) as stream:
                device = sd.query_devices(stream.device)["name"]
                backend = "WASAPI" if options else "padrão"
                while True:
                    try:
                        block, overflow = frames.get(timeout=2.5)
                    except queue.Empty:
                        raise TimeoutError("Sem resposta da entrada de áudio") from None
                    if len(block) != 960:
                        raise OSError("Bloco de áudio incompleto")
                    started = True
                    yield device, backend, block, overflow
        except (sd.PortAudioError, TimeoutError, ValueError, OSError):
            if started or not options:
                raise


def capture():
    comtypes.CoInitialize()
    try:
        capture_loop()
    finally:
        comtypes.CoUninitialize()


def capture_loop():

    try:
        m = model()
    except Exception as e:
        status("Falha no modelo • " + type(e).__name__, "#b33230")
        return
    threading.Thread(target=action_loop, daemon=True).start()
    threading.Thread(target=decode, args=(m,), daemon=True).start()
    while not stop.is_set():
        if paused:
            status("Pausado", "#687681")
            while paused and not stop.wait(0.1):
                pass
            continue
        try:
            restart_audio.clear()
            mic_free.clear()
            if paused:
                continue
            refresh_inputs()
            endpoint = A.GetMicrophone().GetId()
            det = Detector()
            end = time.monotonic()
            peak = 0
            refresh = end
            first = True
            with closing(microphone()) as stream:
                for device, backend, block, overflow in stream:
                    if paused or stop.is_set() or restart_audio.is_set():
                        break
                    if first:
                        first = False
                        status("Escutando • Clique para pausar")
                        report("Entrada", device + " • " + backend)
                    if overflow:
                        det.reset()
                    peak = max(
                        peak,
                        int(np.max(np.abs(np.frombuffer(block, np.int16).astype("f")))),
                    )
                    if time.monotonic() - refresh > 3:
                        if A.GetMicrophone().GetId() != endpoint:
                            report("Entrada", "Troca de dispositivo • reconectando")
                            break
                        report(
                            "Entrada",
                            device
                            + " • pico "
                            + str(round(peak * 100 / 32768, 1))
                            + "%",
                        )
                        refresh = time.monotonic()
                        peak = 0
                    audio = det.push(bytes(block))
                    if not audio and det.active and det.silence == 0:
                        end = time.monotonic()
                    if audio and not paused and not restart_audio.is_set():
                        if jobs.full():
                            try:
                                jobs.get_nowait()
                            except queue.Empty:
                                pass
                        jobs.put_nowait((generation, time.monotonic(), end, audio))
        except Exception as e:
            if not paused and not stop.is_set():
                report("Entrada", f"{type(e).__name__} • {str(e)[:130]}")
                status("Reconectando microfone…", "#b33230")
                restart_audio.wait(3)
        finally:
            mic_free.set()


def reset_listener(icon, item):
    """Reopen the default input without unloading the model or losing preferences."""
    global generation, last
    if studio_lock.locked() or busy.locked():
        icon.notify("Aguarde o fim da ação atual.", "Sky Listener")
        return
    generation += 1
    last = 0
    restart_audio.set()
    report("Escuta", "Reiniciada" if not paused else "Pausa mantida")
    if paused:
        icon.notify(
            "A escuta continua pausada. Clique no ícone para retomar.", "Sky Listener"
        )


def clear_personalization():
    # Only remove known, app-owned files. Do not follow a redirected profiles directory.
    if folder.is_symlink() or folder.is_junction():
        raise OSError("Pasta de treinos redirecionada")
    for key in catalog:
        (folder / (key + ".npz")).unlink(missing_ok=True)
    references_path.unlink(missing_ok=True)
    pop_flag.unlink(missing_ok=True)
    book.path.unlink(missing_ok=True)


def factory_reset(icon, item):
    return request_confirmation(icon, "factory")


def request_confirmation(icon, kind):
    # Let the native popup finish processing the click before creating a dialog.
    if not studio_lock.acquire(False):
        return
    worker = threading.Thread(
        target=confirm_in_background, args=(icon, kind), daemon=True
    )
    try:
        worker.start()
        return worker
    except RuntimeError:
        studio_lock.release()
        raise


def confirm_in_background(icon, kind):
    global generation, last
    try:
        if stop.wait(0.12):
            return
        dialog = subprocess.run(
            [sys.executable, str(project / "confirmar.py"), kind],
            cwd=project,
            check=False,
        )
        if stop.is_set() or dialog.returncode == 0:
            return
        if dialog.returncode != 42:
            icon.notify(
                "Não foi possível abrir a confirmação. Nenhum dado foi apagado.",
                "Sky Listener",
            )
            return
        if not busy.acquire(False):
            icon.notify(
                "Aguarde o fim da ação atual e tente novamente.", "Sky Listener"
            )
            return
        try:
            if kind == "legacy":
                remove_legacy()
                return
            if kind != "factory":
                return
            generation += 1
            last = 0
            try:
                clear_personalization()
                icon.notify(
                    "Treinos removidos e preferências restauradas.", "Sky Listener"
                )
            finally:
                reload_phrases()
                generation += 1
                restart_audio.set()
        finally:
            busy.release()
    except OSError:
        icon.notify(
            "Não foi possível concluir a ação. Confira os arquivos do aplicativo.",
            "Sky Listener",
        )
    finally:
        studio_lock.release()
        if not stop.is_set():
            icon.update_menu()


def tray_menu():
    Item, Menu = pystray.MenuItem, pystray.Menu

    def available(item):
        return not studio_lock.locked()

    skydive = Menu(
        Item("Abrir em texto", show_composer, enabled=available),
        Item("Testar voz", test_voice, enabled=available),
        Item(
            "Silenciar e recolher",
            lambda: threading.Thread(target=farewell, daemon=True).start(),
            enabled=available,
        ),
        Menu.SEPARATOR,
        Item(
            "Autorizar voz e janela nesta sessão",
            authorize,
            enabled=lambda item: (
                (project / "SkyListener.exe").is_file() and not voice_key.enabled()
            ),
        ),
    )
    settings = Menu(
        Item("Frases…", manage_phrases, enabled=available),
        Item("Estúdio de voz…", open_studio, enabled=available),
        Item("Guia de frases", show_calls),
        Menu.SEPARATOR,
        Item("Skydive", skydive),
        Item("Ver diagnóstico", diagnostic),
        Item(
            "Apagar referências antigas…",
            forget_refs,
            visible=lambda item: bool(refs),
            enabled=available,
        ),
        Menu.SEPARATOR,
        Item("Sair", close),
    )
    return Menu(
        Item("Alternar escuta", toggle, default=True, visible=False),
        Item("Configurações", settings),
        Item("Resetar", reset_listener, enabled=available),
        Item("Restaurar configurações de fábrica…", factory_reset, enabled=available),
    )


if __name__ == "__main__":
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    lock = k.CreateMutexW(None, False, "Local\\SkyListenerWakePT")
    if ctypes.get_last_error() == 183:
        ctypes.windll.user32.MessageBoxW(
            0,
            "O Sky Listener já está aberto na bandeja do Windows.",
            "Sky Listener",
            64,
        )
        sys.exit()
    if not (root / "model" / "model.bin").exists():
        user.MessageBoxW(
            None, "Execute instalar.cmd antes de iniciar.", "Sky Listener", 16
        )
        sys.exit(1)
    icon = pystray.Icon(
        "SkyListener", picture("#086483"), "Sky Listener • Carregando", tray_menu()
    )

    def setup(icon):
        icon.visible = True
        threading.Thread(target=track_reopening, daemon=True).start()
        threading.Thread(target=capture, daemon=True).start()
        if "--authorize" in sys.argv:
            authorize()

    report_profiles()
    report("Entrada", "Iniciando")
    icon.run(setup)
