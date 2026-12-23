"""Portuguese commands, settings and local user-approved acoustic profiles."""

import json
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
GREETINGS = ("Bom dia", "Boa tarde", "Boa noite", "Boa madrugada")
GOODBYES = ("Tchau", "Até mais", "Até logo", "Adeus")
DEFAULT_IDS = tuple(
    ["greeting_" + norm(p + "Sky") for p in GREETINGS]
    + [
        "dailybye_tchausky",
        "formalbye_atemaissky",
        "formalbye_atelogosky",
        "formalbye_adeussky",
    ]
)
DEFAULTS = frozenset(DEFAULT_IDS)
EXTRAS = (
    "aparece aí",
    "apareça aqui",
    "vem cá",
    "venha cá",
    "vem aqui",
    "chega mais",
    "dá um alô",
    "acorda",
    "acorda aí",
    "levanta",
    "dê o ar das graças",
    "dê as caras",
    "mostre as caras",
    "bora",
    "bora acordar",
    "apareça logo",
    "venha aqui",
    "apareça, por favor",
    "apareça, meu amigo",
    "apareça, meu querido",
    "apareça, meu consagrado",
    "meu filho, cadê você",
    "aparece aí, meu filho",
    "venha cá, meu filho",
    "meu filho, eu lhe invoco",
    "meu consagrado, chega mais",
    "venha cá, meu amigo",
    "acorde, por favor",
)
NAME = r"(?:sky|skai|skay|scai|escai|esquai|esquay|eskai|eskay|esky|escay|iscai|esqui)(?:dive|daive|daivi|daiv|daif|divi|div|diving|dai)?"
# Alternative transcriptions belong to one catalog item, never to a global trigger.
ALIASES = {
    "tchausky": (
        "chausky",
        "tchaosky",
        "tiaosky",
        "tialsky",
        "xausky",
        "ciaosky",
        "tchawsky",
    ),
    "skyapareca": ("skyaparece", "skyaparica", "skyapareza", "skyaparessa"),
    "skyabraoportal": ("skyabroportal", "skyabrooportal"),
    "skyentreemcena": ("skyentrememcena", "skyentraemcena"),
    "skyaoresgate": ("skyalresgate",),
    "skyacorde": ("skyacode",),
    "skymissaocumprida": ("skymissaocomprida",),
    "recolhasesky": ("recolhacesky", "recolhassesky"),
    "skyapareceai": ("skyaparecaai",),
    "acordacriancapapaichegou": (
        "acordacriancaopapaichegou",
        "acordaacriancapapaichegou",
        "acordaacriancaopapaichegou",
    ),
    "oheagoraquempoderamedefender": (
        "eagoraquempoderamedefender",
        "oeagoraquempoderamedefender",
        "oueagoraquempoderamedefender",
    ),
    "oheagoraquempoderanosdefender": (
        "eagoraquempoderanosdefender",
        "oeagoraquempoderanosdefender",
        "oueagoraquempoderanosdefender",
    ),
    "naocontavamcomaminhaastucia": (
        "naocontavamcomaminhaastuce",
        "naocontavamcomminhaastucia",
    ),
    "pelospoderesdegrayskull": ("pelospoderesdegrasco", "pelospoderesdegreiscol"),
    "mestredosmagosapareca": ("mestredosmagusapareca",),
    "ativarobatsinal": ("ativarobatesinal",),
    "acciosky": ("axeosky", "axusky", "aciosky"),
    "skyeulheinvoco": ("skyeulheinvocou", "skyeuliinvoco", "skyeulinvoku"),
    "skyeuteinvoco": ("skyeuteinvocou", "skyeutiinvoco"),
}


def canonical(text):
    text = re.sub(r"\b8[. ]?000\b", "oito mil", text)
    text = re.sub(r"\b8\b", "oito", text)
    t = norm(text)
    t = re.sub("^" + NAME, "sky", t)
    return re.sub(NAME + "$", "sky", t)


def catalog(classics, pop):
    items = {}

    def group(key, category, action, entries):
        for phrase in entries:
            items[key + "_" + norm(phrase)] = (category, action, phrase)

    group("greeting", "Padrão", "Abrir", [p + ", Sky" for p in GREETINGS])
    for key, p in zip(DEFAULT_IDS[4:], GOODBYES):
        items[key] = ("Padrão", "Despedir", p + ", Sky")
    group("formal", "Formais", "Abrir", ["Sky, " + p for p in FORMAL_OPEN])
    group(
        "formalbye",
        "Formais",
        "Despedir",
        [p + ", Sky" for p in FORMAL_CLOSE if p not in GOODBYES],
    )
    group(
        "daily",
        "Cotidianas",
        "Abrir",
        ["Sky, " + p for g in classics.values() for p in g]
        + ["Sky, apareça, meu filho", "Sky, meu filho, apareça"],
    )
    group(
        "dailybye",
        "Cotidianas",
        "Despedir",
        [p + ", Sky" for p in CASUAL_CLOSE if p not in GOODBYES],
    )
    group("pop", "Memes", "Abrir", [p for _, p in pop])
    group("popbye", "Memes", "Despedir", ["Sky, " + p for p in MEME_CLOSE])
    group("extra", "Cotidianas", "Abrir", ["Sky, " + p for p in EXTRAS])
    group("reverse", "Cotidianas", "Despedir", ["Sky, " + p.lower() for p in GOODBYES])
    return items


class PhraseBook:
    """The same allow-list controls text, split utterances and voice training."""

    def __init__(self, items, path):
        self.items = items
        self.path = path
        self.forms = {}
        for key, (kind, action, phrase) in items.items():
            t = canonical(phrase)
            for variant in (t, *ALIASES.get(t, ())):
                self.forms[variant] = key
            if (
                key not in DEFAULTS
                and not key.startswith("reverse_")
                and (action == "Despedir" or key.startswith("formal_"))
            ):
                reverse = t[3:] + "sky" if t.startswith("sky") else "sky" + t[:-3]
                self.forms[reverse] = key
        self.reload()

    def reload(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
            if not isinstance(data, dict) or not all(
                isinstance(data.get(k), list) for k in ("enabled", "deleted")
            ):
                raise ValueError()
            deleted = set(data["deleted"]).intersection(self.items) - DEFAULTS
            enabled = set(data["enabled"]).intersection(self.items) - deleted - DEFAULTS
        except (OSError, ValueError, TypeError):
            enabled, deleted = set(), set()
        self.enabled, self.deleted = enabled, deleted
        self.active = DEFAULTS.union(enabled)
        self.prefixes = {
            v[:i]
            for v, k in self.forms.items()
            if k in self.active
            for i in range(3, len(v))
        }

    def change(self, key, state):
        if (
            key not in self.items
            or key in DEFAULTS
            or state not in ("enabled", "deleted", "optional")
        ):
            raise ValueError("Opção inválida")
        enabled = self.enabled - {key}
        deleted = self.deleted - {key}
        if state == "enabled":
            enabled.add(key)
        elif state == "deleted":
            deleted.add(key)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                dict(enabled=sorted(enabled), deleted=sorted(deleted)), indent=2
            ),
            encoding="utf8",
        )
        tmp.replace(self.path)
        self.reload()

    def key(self, text):
        return self.forms.get(canonical(text))

    def classify(self, text):
        key = self.key(text)
        if key in self.active:
            return "chamada" if self.items[key][1] == "Abrir" else "despedida"
        return "desativada" if key else None

    def selected(self):
        return {k: v for k, v in self.items.items() if k in self.active}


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
