"""Catálogo de cartas, validação e persistência de decks."""

import json
from functools import partial

from cartas_base import Lacaio
from constantes import (
    DECK_FILE,
    DECKS_FILE,
    LIM_HEROI,
    LIM_LACAIO,
    MAX_HEROIS,
    MAX_NOME_DECK,
    RNG,
    TAM_DECK,
    slug,
)
from feiticos import FEITICOS
from herois import HEROIS, Jesthar, Loch, Zephyr
from invocacoes import INVOCACOES
from lacaios import LACAIOS

FAB = {H.__name__: H for H in HEROIS}
for _m in LACAIOS:
    FAB[_m.nome] = partial(Lacaio, _m)
for _f in FEITICOS:
    FAB[_f.nome] = _f.criar

ORDEM = [H.__name__ for H in HEROIS] + [m.nome for m in LACAIOS] + [f.nome for f in FEITICOS]
EH_HEROI = {i: i in {H.__name__ for H in HEROIS} for i in ORDEM}


def lim_carta(i):
    return LIM_HEROI if EH_HEROI[i] else LIM_LACAIO


def n_herois(d):
    return sum(n for i, n in d.items() if EH_HEROI.get(i))


def deck_valido(d):
    try:
        return (
            isinstance(d, dict)
            and sum(d.values()) == TAM_DECK
            and all(i in FAB and isinstance(n, int) and 0 < n <= lim_carta(i) for i, n in d.items())
            and n_herois(d) <= MAX_HEROIS
        )
    except TypeError:
        return False


def deck_padrao():
    d = {Loch.__name__: 2, Jesthar.__name__: 2}
    for m in LACAIOS[:8]:
        d[m.nome] = 2
    return d


def deck_aleatorio():
    d = {h.__name__: 2 for h in RNG.sample(HEROIS, 2)}
    while sum(d.values()) < TAM_DECK:
        i = RNG.choice([x for x in ORDEM if not EH_HEROI[x]])
        if d.get(i, 0) < LIM_LACAIO:
            d[i] = d.get(i, 0) + 1
    return d


def expandir(d):
    return [i for i, n in sorted(d.items()) for _ in range(n)]


def _limpar_deck_dict(d):
    if not isinstance(d, dict):
        return None
    r = {i: n for i, n in d.items() if i in FAB and isinstance(n, int) and 0 < n <= lim_carta(i)}
    while n_herois(r) > MAX_HEROIS:
        i = next(x for x in r if EH_HEROI[x])
        r[i] -= 1
        r = {k: v for k, v in r.items() if v}
    while sum(r.values()) > TAM_DECK:
        i = next(iter(r))
        r[i] -= 1
        if not r[i]:
            del r[i]
    return r


def carregar_deck():
    try:
        with open(DECK_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if deck_valido(d):
            return d
        limpo = _limpar_deck_dict(d)
        if limpo is not None:
            return limpo
    except (OSError, ValueError):
        pass
    return deck_padrao()


def salvar_deck(d):
    try:
        with open(DECK_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def carregar_decks_salvos():
    try:
        with open(DECKS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            out = {}
            for nome, d in data.items():
                if isinstance(nome, str) and nome.strip():
                    cd = _limpar_deck_dict(d)
                    if cd is not None:
                        out[nome.strip()[:MAX_NOME_DECK]] = cd
            return out
    except (OSError, ValueError):
        pass
    return {}


def salvar_decks_salvos(ds):
    try:
        with open(DECKS_FILE, "w", encoding="utf-8") as f:
            json.dump(ds, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def lista_imagens():
    nomes = (
        [(H.img, H.nome) for H in HEROIS]
        + [(Zephyr.IMG_N2, f"{Zephyr.NOME_CURTO} Nível 2"), (Zephyr.IMG_N3, f"{Zephyr.NOME_CURTO} Nível 3")]
        + [(slug(m.nome), m.nome) for m in LACAIOS]
        + [(f.img or slug(f.nome), f"{f.nome} (feitiço)") for f in FEITICOS]
        + [(u.img, f"{u.nome} (invocação)") for u in INVOCACOES]
    )
    return (
        "\n".join(f"assets/{k}.png   <- {n}" for k, n in nomes)
        + "\nassets/musica.ogg (ou .mp3/.wav)   <- música de fundo"
    )
