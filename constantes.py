"""Constantes, enums e utilitários compartilhados de Ordem do Fluxo."""

import os
import random
import unicodedata

DIR = os.path.dirname(os.path.abspath(__file__))

NEXUS = 20
MAX_MESA = 6
MAX_MANA = 10
MAX_MAO = 7
TAM_DECK = 20
LIM_HEROI = 3
LIM_LACAIO = 4
MAX_HEROIS = 6
PORTA = 5555

MAO_INICIAL = 4
DANO_SEM_CARTAS = 2
CARTAS_FEITICO = 2
MAX_DECKS_SALVOS = 7
MAX_NOME_DECK = 22

NOME_DECK_PADRAO = "Meu Deck"
BOTAO_DECK = "CRIAR / EDITAR DECK"
NOME_IA = "Mestre Sombrio"
NOME_LOCAL = "Você"
NOME_REMOTO = "Oponente"

DECK_FILE = os.path.join(DIR, "deck_ordem_do_fluxo.json")
DECKS_FILE = os.path.join(DIR, "decks_salvos.json")

RNG = random.Random()  # toda aleatoriedade da partida passa por aqui (semente compartilhada no PvP)
LOG, HIST, PEND = [], [], []  # PEND: decisões pendentes (substituir unidade / descartar carta)
FX_EVENTOS = []  # fila de eventos visuais de dano direto por efeitos
COMBATE_OBS = None  # coletor opcional de passos de combate para animação


class Palavra:
    """Palavras-chave das unidades."""

    ESQUIVO = "Esquivo"
    BARREIRA = "Barreira"
    ATAQUE_RAPIDO = "Ataque Rápido"
    ESMAGAR = "Esmagar"
    ROUBO_DE_VIDA = "Roubo de Vida"


class Tipo:
    LACAIO = "Lacaio"
    HEROI = "Herói"
    INVOCACAO = "Invocação"
    FEITICO = "Feitiço"


class Controle:
    """Quem controla um jogador."""

    LOCAL = "local"
    REMOTO = "remoto"
    IA = "ia"


class Etapa:
    """Etapas de um turno."""

    PRINCIPAL = "main"
    ROCK = "rock"
    BLOQUEIO = "bloq"
    REVISAO = "rev"


class Tela:
    MENU = "menu"
    DECK = "deck"
    ESCOLHER_DECK = "escolher_deck"
    PVP = "pvp"
    HOST = "host"
    ENTRAR = "join"
    JOGO = "jogo"
    SALAS = (PVP, HOST, ENTRAR)
    FORA_DA_PARTIDA = (MENU, DECK, ESCOLHER_DECK) + SALAS


class Acao:
    """Ações trocadas entre os jogadores (os valores fazem parte do protocolo PvP)."""

    JOGAR = "jogar"
    ATACAR = "atq"
    FIM = "fim"
    ROCK = "rock"
    BLOQUEAR = "bloq"
    CONFIRMAR = "confirma"
    REFAZER = "refazer"
    SUBSTITUIR = "sub"
    DESCARTAR = "desc"
    SACRIFICAR = "sacrif"
    DECK = "deck"
    DESCONECTOU = "_desc"


class Pendencia:
    INVOCACAO = "invoc"
    DESCARTE = "desc"
    SACRIFICIO = "sacrif"


class TipoEfeito:
    CURA = "cura"
    TIRO = "tiro"
    AREA = "area"
    COMPRA = "compra"
    BUFF = "buff"
    GRITO = "grito"
    INVOCA = "invoca"
    FLUXO = "nexus"


KWD = {
    Palavra.ESQUIVO: "só pode ser bloqueado por esquivos",
    Palavra.BARREIRA: "anula o próximo dano",
    Palavra.ATAQUE_RAPIDO: "bate primeiro; se matar, não sofre dano",
    Palavra.ESMAGAR: "dano excedente vai ao Fluxo",
    Palavra.ROUBO_DE_VIDA: "dano causado cura seu Fluxo",
}


def log(m):
    LOG.append(m)
    del LOG[:-8]
    HIST.append(m)


def emitir_fx(evento):
    FX_EVENTOS.append(evento)


class Fim(Exception):
    pass


def checar(j):
    if j.nexus <= 0:
        raise Fim(j)


def curar(j, n):
    j.nexus = min(NEXUS, j.nexus + n)


def slug(n):
    """Nome do arquivo de imagem de uma carta: minúsculas, sem acento, espaços -> '_'."""
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower().replace("_", " ")
    return "_".join("".join(c for c in n if c.isalnum() or c == " ").split())


def valor(u):
    """Avaliação simples usada pela IA para priorizar cartas e trocas."""
    if getattr(u, "tipo", None) == Tipo.FEITICO:
        return u.custo + 3
    return u.atk + u.hp + 2 * len(u.kw) + (2 if u.heroi else 0)
