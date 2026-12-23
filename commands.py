"""Portuguese commands, settings and local user-approved acoustic profiles."""

import re
import unicodedata
from pathlib import Path
import numpy as np


def norm(s):
    return re.sub("[^a-z]", "", unicodedata.normalize("NFD", s.lower()))


FORMAL_OPEN = (
    "iniciar atendimento",
    "iniciar sessão",
    "estou pronto",
    "preciso de ajuda",
    "abra o assistente",
    "ativar modo de voz",
)
FORMAL_CLOSE = (
    "Até mais",
    "Até logo",
    "Adeus",
    "Até breve",
    "Até amanhã",
    "Pode encerrar",
    "Encerrar por hoje",
    "Encerrar atendimento",
    "Encerrar sessão",
    "Recolha a janela",
    "Pode se retirar",
)
CASUAL_CLOSE = (
    "Tchau",
    "Tchau tchau",
    "Falou",
    "Até depois",
    "Pode descansar",
    "Pode sair",
    "Recolha-se",
    "Fim de expediente",
    "Já deu por hoje",
)
MEME_CLOSE = (
    "Missão cumprida",
    "Fim de transmissão",
    "Volte para a Batcaverna",
    "Pode voltar para a Pokébola",
    "Fecha o portal",
    "Dispensado, soldado",
    "Câmbio, desligo",
    "Modo soneca",
)
NAME = r"(?:e|ei|oh|o)?(?:sky|skai|skay|scai|escai|esquai|esquay|eskai|eskay|esky|escay|iscai|esqui)(?:dive|daive|daivi|daiv|daif|divi|div|diving|dai)?"
NORMAL = {norm(x) for x in FORMAL_CLOSE + CASUAL_CLOSE} | {
    "tchau",
    "chau",
    "tchao",
    "tial",
    "tiao",
    "tchauzinho",
    "xau",
    "ciao",
    "recolhace",
    "recolhasse",
    "ateaproxima",
    "ateamais",
    "tchaw",
    "ateloguinho",
}
MEMES = {norm(x) for x in MEME_CLOSE} | {"missaocomprida", "missaocumprida"}
FORMAL = {norm(x) for x in FORMAL_OPEN}


def command(s, choices):
    # Match the whole utterance. Never act on a quotation, a bare name or a negation.
    t = norm(s)
    n = re.match(NAME, t)
    if n and t[n.end() :] in choices:
        return True
    return any(t.startswith(c) and re.fullmatch(NAME, t[len(c) :]) for c in choices)


def closing(s, memes=True):
    return command(s, NORMAL) or (memes and command(s, MEMES))


def formal(s):
    return command(s, FORMAL)


def catalog(classics, pop):
    items = []

    def group(key, category, action, entries):
        for phrase in entries:
            items.append((key + "_" + norm(phrase), category, action, phrase))

    group("formal", "Formais", "Abrir", ["Sky, " + p for p in FORMAL_OPEN])
    group("formalbye", "Formais", "Despedir", [p + ", Sky" for p in FORMAL_CLOSE])
    group(
        "daily",
        "Cotidianas",
        "Abrir",
        ["Sky, " + p for g in classics.values() for p in g]
        + ["Sky, apareça, meu filho", "Sky, meu filho, apareça"],
    )
    group("dailybye", "Cotidianas", "Despedir", [p + ", Sky" for p in CASUAL_CLOSE])
    group("pop", "Memes", "Abrir", [p for _, p in pop])
    group("popbye", "Memes", "Despedir", ["Sky, " + p for p in MEME_CLOSE])
    return {k: (category, action, phrase) for k, category, action, phrase in items}


def load_profiles(folder, items):
    result = {}
    for p in Path(folder).glob("*.npz"):
        if p.stem not in items:
            continue
        try:
            with np.load(p, allow_pickle=False) as z:
                pair = (z["a"], z["b"])
            if all(
                a.ndim == 2
                and 12 <= len(a) <= 140
                and a.shape[1] == 785
                and a.dtype == np.float32
                and np.isfinite(a).all()
                for a in pair
            ):
                result[p.stem] = pair
        except (OSError, KeyError, ValueError, EOFError):
            continue
    return result


def save_profile(folder, key, pair, items):
    if key not in items or len(pair) != 2:
        raise ValueError("Referência incompleta")
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / (key + ".npz")
    tmp = p.with_suffix(".part")
    try:
        with tmp.open("wb") as f:
            np.savez_compressed(f, a=pair[0], b=pair[1])
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)


def closest(r, profiles, items, metric, memes=True):
    if r is None:
        return None
    scores = []
    for key, (a, b) in profiles.items():
        category, action, _ = items[key]
        if category == "Memes" and not memes:
            continue
        if not 0.64 * min(len(a), len(b)) <= len(r) <= 1.48 * max(len(a), len(b)):
            continue
        d1 = metric(r, a)
        if d1 > 0.58:
            continue
        d2 = metric(r, b)
        limit = 0.46 if action == "Despedir" else 0.51
        if d2 < 0.58 and (d1 + d2) / 2 < limit:
            scores.append(((d1 + d2) / 2, action))
    if not scores:
        return None
    scores.sort()
    best, action = scores[0]
    if any(a != action and d - best < 0.075 for d, a in scores):
        return None
    return action
