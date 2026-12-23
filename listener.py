"""Local Portuguese wake phrases and Windows integration for Skydive."""

import ctypes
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
from comtypes import CLSCTX_ALL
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


def show_composer():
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
    h = composer()
    if h and not window_change(h, True):
        if not composer() and overlays(h):
            activate()
        return "Não foi possível recolher a caixa"
    time.sleep(0.15)
    if listening():
        return "Voz ainda ativa • use Ctrl+D"
    remaining = composer()
    if h and not remaining and overlays(h):
        activate()
        return "Sobreposição ainda ativa • caixa restaurada"
    return "Caixa recolhida" if not remaining else "A caixa continua aberta"


def farewell():
    global last
    if not busy.acquire(False):
        return
    comtypes.CoInitialize()
    try:
        state = dismiss()
        report("Despedida", state)
        report("Skydive", state)
        ok = state in ("Caixa recolhida", "Caixa já recolhida")
        status("Pronto para ouvir" if ok else state, "#086483" if ok else "#AC6308")
        if not ok:
            icon.notify(state, "Sky Listener")
    except Exception as exc:
        report("Despedida", type(exc).__name__)
        status("Confira o microfone do Skydive", "#AC6308")
    finally:
        last = time.monotonic() - 5.3
        comtypes.CoUninitialize()
        busy.release()


def open_voice():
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


def normalize(text):
    text = re.sub(r"\b8[. ]?000\b", "oito mil", text)
    text = re.sub(r"\b8\b", "oito", text)
    return re.sub("[^a-z]", "", unicodedata.normalize("NFD", text.lower()))


phrases = {normalize(p) for group in CALLS.values() for p in group}
name_pattern = r"(?:e|ei|hey|oi|o)?(?:sky|skay|iscai|esqui|skai|scai|scay|cai|cay|sica|skaie|ska)(?:daife|daif|daivi|dive|diving|daive|daivi|daiv|dai|divi|div|daivy)?"
invocation = r"(?:eu|o)(?:lhe|li|le|l|te|ti)(?:invoco|invocou|envoco|invoku|invoca|invoque|invoko|imvoco|emvoco)"
trigger = re.compile(
    name_pattern
    + "(?:"
    + invocation
    + "|"
    + "|".join(
        sorted(
            phrases
            | {
                "abrooportal",
                "abroportal",
                "entrememcena",
                "entraemcena",
                "alresgate",
                "acode",
            }
        )
    )
    + ")"
)


def tolerant(text):
    if any(
        w in text
        for w in [
            "nao",
            "nunca",
            "pareceu",
            "parecia",
            "parecer",
            "inform",
            "ninguem",
            "sem",
            "deixe",
        ]
    ):
        return False
    n = re.match(name_pattern, text)
    if not n:
        return False
    rest = text[n.end() :]
    if rest in ("aparica", "apareza", "aparessa", "apareca"):
        return True
    if re.fullmatch(r"(?:a|ah|ha)?p(?:a|e)?r(?:e|i)(?:c|ss|s|sc|z)(?:a|e|i)", rest):
        return True
    if re.fullmatch(
        r"(?:eu|el|e|o)(?:lhe|le|li|ti|te|t|l)(?:in|en|im|em)v(?:o|u)(?:c|k|qu|g)(?:o|u|ou|a)",
        rest,
    ):
        return True
    return False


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
profiles = commands.load_profiles(folder, catalog)
pop_flag = root / "pop-desativado"
pop_enabled = not pop_flag.exists()


def toggle_pop(icon, item):
    global pop_enabled, generation
    if pop_enabled:
        pop_flag.touch()
    else:
        pop_flag.unlink(missing_ok=True)
    pop_enabled = not pop_enabled
    generation += 1
    report_profiles()


pop_forms = {normalize(line) for _, line in POP}
pop_forms.update(
    {
        "naocontavamcomaminhaastuce",
        "mestredosmagusapareca",
        "ativarobatesinal",
        "ativarobatsinal",
        "naocontavamcomminhaastucia",
        "naocontavamcomaminhaastucia",
    }
)
stark = r"acorda(?:a)?crianca"
home = r"o?papai(?:chegou|chego|shego)"
chap = r"(?:oh|o|ou|ah)?eagora"
help_me = r"quempodera(?:me|nos)defender"
pop_pattern = re.compile(
    "|".join(
        [
            stark + home,
            chap + help_me,
            r"pelospoderesdegr(?:ay|ei|a|e)s(?:kull|kul|col|co|cow|cou|cal|caul|coll)",
            r"(?:accio|acio|axeo|axu|aksio|assio|assiu|acsio)" + name_pattern,
            name_pattern
            + r"(?:euescolhovoce|tomeapilulavermelha|ligueocapacitordefluxo|escolhaseulutador|chamaoadultoresponsavel)",
        ]
    )
)


def pop_match(t):
    return pop_enabled and (t in pop_forms or bool(pop_pattern.fullmatch(t)))


def fragment(t):
    if pop_enabled:
        for pattern, tag in (
            (stark, "inicio_stark"),
            (home, "fim_stark"),
            (chap, "inicio_chap"),
            (help_me, "fim_chap"),
        ):
            if re.fullmatch(pattern, t):
                return tag
    return None


def join_call(result, pending, token, stamp):
    if result in ("chamada", "acustica"):
        return True
    if not pending or pending[0] != token or stamp - pending[1] >= 4:
        return False
    return (pending[2], result) in [
        ("nome", "complemento"),
        ("inicio_stark", "fim_stark"),
        ("inicio_chap", "fim_chap"),
    ]


address = r"(?:meu(?:filho|filio|fio|fi|amigo|querido|jovem|parceiro|consagrado|campeao|rei|garoto)|minha(?:filha|amiga|querida)|filhao|filhote|meufilho|porfavor|fazfavor)"
before = re.compile("^" + address)
after = re.compile(address + "$")
extras = {
    "aparecaai",
    "apareceai",
    "aparecaaqui",
    "vemca",
    "venhaca",
    "vemaqui",
    "chegamais",
    "daumalo",
    "acorda",
    "acordaai",
    "levanta",
    "deoardasgracas",
    "deascaras",
    "mostreascaras",
    "bora",
    "boraacordar",
    "aparecai",
    "aparecalogo",
    "venhaaqui",
}


def trim_address(t):
    for _ in range(2):
        t = after.sub("", before.sub("", t))
    return t


def natural(t):
    n = re.match(name_pattern, t)
    if not n:
        return False
    rest = trim_address(t[n.end() :])
    if not rest or re.search(
        "nao|nunca|pareceu|parecer|parecia|inform|ninguem|deixe", rest
    ):
        return False
    return (
        rest in extras
        or rest in phrases
        or tolerant("sky" + rest)
        or bool(trigger.fullmatch("sky" + rest))
        or pop_match("sky" + rest)
    )


def pop_flex(t):
    if not pop_enabled or not t:
        return False
    # A recognizer may add a leading wake word. Keep the full quote mandatory.
    bare = re.sub("^" + name_pattern, "", t, count=1)
    for text in {t, bare}:
        if pop_match(text):
            return True
        if re.fullmatch(
            r"(?:ei|e|oh|o)?acord[aeou](?:a|de)?(?:crianc[ae]s?|crenca|crianca)(?:o)?(?:papai|papa|pai)(?:chegou|chego|shego|xegou)",
            text,
        ):
            return True
        if re.fullmatch(
            r"(?:(?:oh|ou|o|ah|e){0,3})agoraquem(?:me|nos)?(?:podera|pudera|poderia)(?:me|nos|mi|nus)?defend(?:er|e)",
            text,
        ):
            return True
        if re.fullmatch(r"naocontava[mn]?com(?:a)?minhaastuci?a", text):
            return True
        if not 13 <= len(text) <= 42:
            continue
        import difflib

        for p in pop_forms:
            if (
                len(p) < 13
                or abs(len(p) - len(text)) > 3
                or ("nao" in text) != ("nao" in p)
            ):
                continue
            if (
                text[:3] == p[:3]
                and difflib.SequenceMatcher(None, text, p).ratio() >= 0.91
            ):
                return True
    return False


def piece_prefix(t):
    if not t:
        return False
    if re.fullmatch(name_pattern + "(?:" + address + ")?", t) or re.fullmatch(
        address, t
    ):
        return True
    if t in commands.NORMAL or (pop_enabled and t in commands.MEMES):
        return True
    if not pop_enabled:
        return False
    return (len(t) >= 4 and any(p.startswith(t) for p in pop_forms)) or bool(
        re.fullmatch(r"(?:oh|o|ou)?e?agora|acorda(?:a)?criancas?|acorda", t)
    )


def matches(text):
    t = normalize(text)
    return (
        commands.formal(t)
        or bool(trigger.fullmatch(t))
        or tolerant(t)
        or natural(t)
        or pop_flex(t)
    )


def show_calls():
    os.startfile(str(project / "Chamadas.txt"))


def guide():
    lines = [
        "SKY LISTENER   /   Guia de voz",
        "",
        "Use Sky ou Skydive. Nas despedidas, diga também o nome.",
        "A despedida silencia a voz e minimiza a caixa. O Listener continua pronto.",
        "O Estúdio de voz permite gravar referências de cada frase.",
        "",
    ]
    for cat in ("Formais", "Cotidianas", "Memes"):
        lines.extend([cat.upper(), ""])
        for action in ("Abrir", "Despedir"):
            lines.append("  " + action)
            lines.extend(
                "    " + phrase
                for kind, act, phrase in catalog.values()
                if kind == cat and act == action
            )
            lines.append("")
    lines.extend(
        [
            "Variações",
            "Você pode dizer “por favor”, “meu filho”, “meu amigo” antes ou depois do pedido.",
            "Use “Tchau, Sky” ou “Sky, tchau”. Evite pausas longas dentro da frase.",
        ]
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


def reference_hit(r, bank):
    for i in (0, 2):
        d1 = distance(r, bank[i])
        if d1 > 0.59:
            continue
        d2 = distance(r, bank[i + 1])
        if max(d1, d2) < 0.59 and (d1 + d2) / 2 < (0.515 if i == 0 else 0.535):
            return True
    return False


def by_sound(m, a):
    bank = refs
    if not bank or not pop_enabled:
        return False
    first, last = bounds(a)
    if not 55 <= last - first <= 160:
        return False
    try:
        return reference_hit(features(m, a), bank)
    except Exception:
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

    def accepts(v):
        return bool(v and (matches(v) or (prev and matches(prev + v))))

    if commands.closing(t, pop_enabled) or (
        prev and commands.closing(prev + t, pop_enabled)
    ):
        return "despedida"
    if accepts(t):
        return "chamada"
    if (
        profiles
        and peak > 0.012
        and not re.search("nao|nunca|pareceu|naoquero|ajudar", t)
    ):
        first, final = bounds(a[:-6240])
        if 24 <= final - first <= 280:
            action = commands.closest(
                features(m, a[:-6240], 24), profiles, catalog, distance, pop_enabled
            )
            if action:
                return "despedida" if action == "Despedir" else "acustica"
    if (
        pop_enabled
        and refs
        and peak > 0.015
        and not re.search("nao|nunca|onibus|ajudar|inform|pareceu", t)
        and by_sound(m, a[:-6240])
    ):
        return "acustica"
    # Only reconsider a substantial unclear segment. Never override explicit negatives.
    if (
        len(a) > 23000
        and peak > 0.025
        and not re.search(
            "nao|nunca|inform|pareceu|parecia|parecer|ajudar|sem|deixe", t
        )
        and (not piece_prefix(t) or re.fullmatch(name_pattern, t))
    ):
        second = read(np.pad(a, (0, 9600)), None)
        if commands.closing(second, pop_enabled) and not re.search(
            "disse|falei|escrev|repita|digite", t
        ):
            return "despedida"
        if accepts(second):
            return "chamada"
        if piece_prefix(second):
            t = second
    if memory is not None:
        start = prev + t if prev and piece_prefix(prev + t) else t
        if piece_prefix(start):
            memory[:] = [token, stamp, start]
    piece = fragment(t)
    if piece:
        return piece
    if re.fullmatch(name_pattern, t):
        return "nome"
    if t and matches("sky" + t):
        return "complemento"
    if re.match(name_pattern, t):
        suffix = t[re.match(name_pattern, t).end() :]
        if "nao" in suffix:
            return "parcial"
        if len(suffix) <= 18 and len(suffix) >= 4:
            import difflib

            near = max(
                (difflib.SequenceMatcher(None, suffix, p).ratio(), p) for p in phrases
            )
            if (
                near[0] >= 0.85
                and near[1] in ("apareca", "eulheinvoco", "euteinvoco")
                and not re.search("pareceu|parecer|apareci|inform", suffix)
            ):
                return "chamada"
            if near[0] > 0.48:
                return "proxima " + near[1] + " " + str(round(near[0] * 100)) + "%"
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
mic_free = threading.Event()
mic_free.set()
restart_audio = threading.Event()
stop = threading.Event()
paused = False
generation = 0
jobs = queue.Queue(2)
last = 0


def status(msg, col="#086483"):
    if paused and not studio_lock.locked():
        msg, col = "Pausado • Clique para retomar", "#687681"
    icon.title = "Sky Listener • " + msg
    icon.icon = picture(col)
    try:
        (root / "estado.txt").write_text(msg, encoding="utf8")
    except OSError:
        pass


def toggle(icon, item):
    global paused, generation
    if studio_lock.locked():
        return
    paused = not paused
    generation += 1
    restart_audio.set()
    status("Retomando escuta…")


def close(icon, item):
    stop.set()
    restart_audio.set()
    icon.stop()


busy = threading.Lock()
stats = {
    "Entrada": "Aguardando",
    "Último trecho": "Nenhum",
    "Última chamada": "Nenhuma",
    "Skydive": "Sem teste",
}


def report(field, value):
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


def enrollment():
    global paused, generation, refs, profiles, pop_enabled
    if not studio_lock.acquire(False):
        return
    prior = paused
    try:
        if busy.locked() or listening():
            icon.notify(
                "Aguarde o fim da sessão de voz do Skydive antes de gravar.",
                "Sky Listener",
            )
            return
        paused = True
        generation += 1
        if not mic_free.wait(3):
            icon.notify(
                "Não foi possível liberar o microfone. Tente de novo.", "Sky Listener"
            )
            return
        status("Estúdio de voz • escuta pausada", "#566977")
        subprocess.run(
            [sys.executable, str(project / "calibrar.py"), "--tray"],
            cwd=project,
            check=True,
        )
    except Exception as exc:
        report("Estúdio", type(exc).__name__)
        icon.notify(
            "Não foi possível abrir a calibração. Confira a instalação.", "Sky Listener"
        )
    finally:
        refs = load_refs()
        profiles = commands.load_profiles(folder, catalog)
        pop_enabled = not pop_flag.exists()
        report_profiles()
        generation += 1
        paused = prior
        studio_lock.release()
        icon.update_menu()


def open_studio():
    def run():
        comtypes.CoInitialize()
        try:
            enrollment()
        finally:
            comtypes.CoUninitialize()

    threading.Thread(target=run, daemon=True).start()


def report_profiles():
    report(
        "Referências",
        f"{len(profiles)} frases treinadas • {len(refs)} amostras anteriores",
    )
    report("Memes", "Ativados" if pop_enabled else "Desativados")


def test_voice():
    threading.Thread(target=launch, args=("Teste manual",), daemon=True).start()


def diagnostic():
    os.startfile(str(root / "Diagnostico.txt"))


def launch(origin="Voz", timing=None):
    global last
    if not busy.acquire(False):
        return
    comtypes.CoInitialize()
    try:
        last = time.monotonic()
        report("Última chamada", origin)
        status("Chamando o Skydive…")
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
        status(
            result, "#086483" if "ativa" in result or "ativo" in result else "#AC6308"
        )
        if "ativa" not in result and "ativo" not in result:
            icon.notify(
                "Com o Skydive em foco, pressione Ctrl+D para falar.",
                "Chamada reconhecida • voz não confirmada",
            )
    except Exception as e:
        report("Skydive", type(e).__name__)
        status("Falha ao ativar a voz", "#AC6308")
    finally:
        last = time.monotonic()
        comtypes.CoUninitialize()
        busy.release()


def decode(m):
    memory = []
    pending = None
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
                    "inicio_stark": "Início de chamada",
                    "inicio_chap": "Início de chamada",
                    "fim_chap": "Fim de chamada",
                    "fim_stark": "Fim de chamada",
                    "nome": "Nome isolado",
                    "complemento": "Frase sem nome",
                    "chamada": "Chamada completa",
                    "parcial": "Nome com frase diferente",
                    "outra": "Não corresponde",
                    "fraco": "Volume baixo",
                    "incerta": "Fala incerta",
                }.get(result, result),
            )
            if result == "despedida":
                pending = None
                memory.clear()
                if stamp > last and time.monotonic() - stamp < 4:
                    farewell()
                continue
            ok = join_call(result, pending, token, stamp)
            pending = (
                (token, stamp, result)
                if result in ("nome", "inicio_stark", "inicio_chap")
                else None
            )
            if ok and stamp - last > 6 and time.monotonic() - stamp < 9:
                launch(
                    "Chamada por referência acústica"
                    if result == "acustica"
                    else "Frase reconhecida no microfone",
                    (end, stamp, started),
                )
        except Exception as e:
            report("Último trecho", "Erro " + type(e).__name__)
        finally:
            del data


def capture():
    try:
        m = model()
    except Exception as e:
        status("Falha no modelo • " + type(e).__name__, "#b33230")
        return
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
            det = Detector()
            end = time.monotonic()
            with sd.RawInputStream(
                samplerate=16000, channels=1, dtype="int16", blocksize=480
            ) as stream:
                device = "Microfone padrão"
                status("Escutando • Clique para pausar")
                report("Entrada", device)
                peak = 0
                refresh = time.monotonic()
                while not paused and not stop.is_set() and not restart_audio.is_set():
                    block, overflow = stream.read(480)
                    if overflow:
                        det.reset()
                    peak = max(
                        peak,
                        int(np.max(np.abs(np.frombuffer(block, np.int16).astype("f")))),
                    )
                    if time.monotonic() - refresh > 3:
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
                    if (
                        audio
                        and not busy.locked()
                        and not paused
                        and not restart_audio.is_set()
                    ):
                        if jobs.full():
                            try:
                                jobs.get_nowait()
                            except queue.Empty:
                                pass
                        jobs.put_nowait((generation, time.monotonic(), end, audio))
        except Exception as e:
            report("Entrada", type(e).__name__)
            status("Verifique o microfone • " + type(e).__name__, "#b33230")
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
    global refs, profiles, pop_enabled, generation, last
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
                refs = load_refs()
                profiles = commands.load_profiles(folder, catalog)
                pop_enabled = not pop_flag.exists()
                report_profiles()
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
        Item("Estúdio de voz…", open_studio, enabled=available),
        Item("Guia de frases", show_calls),
        Item(
            "Memes e cultura pop",
            toggle_pop,
            checked=lambda item: pop_enabled,
            enabled=available,
        ),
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
        threading.Thread(target=capture, daemon=True).start()
        if "--authorize" in sys.argv:
            authorize()

    report_profiles()
    report("Entrada", "Iniciando")
    icon.run(setup)
