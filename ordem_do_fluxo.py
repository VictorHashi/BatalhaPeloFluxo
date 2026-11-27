#!/usr/bin/env python3
"""ORDEM DO FLUXO - card game gráfico (pygame) inspirado em Legends of Runeterra.
Requisitos:  pip install pygame     |  Rodar:  python3 ordem_do_fluxo.py
Mantenha a pasta 'assets' (com as imagens dos heróis e lacaios) ao lado deste arquivo.
Imagens: assets/<nome>.png (ver IMAGENS NECESSÁRIAS ao rodar: python3 ordem_do_fluxo.py --imagens).
Música: coloque assets/musica.ogg (ou .mp3/.wav); toca em loop ao abrir o jogo, volume inicial 30%.

PVP: um jogador escolhe CRIAR SALA e passa o código mostrado ao outro, que escolhe ENTRAR EM SALA.
O código representa o IP do anfitrião (porta TCP 5555). Na mesma rede funciona direto; pela internet
o anfitrião precisa liberar a porta 5555 no roteador (ou usar ZeroTier/Radmin/Hamachi) - nesse caso o
convidado também pode digitar 'IP:porta' no lugar do código.
O deck é salvo automaticamente em 'deck_ordem_do_fluxo.json' ao lado deste arquivo."""
import os, sys, random, json, socket, threading, queue, unicodedata
import pygame

DIR = os.path.dirname(os.path.abspath(__file__))
NEXUS, MAX_MESA, MAX_MANA, MAX_MAO, TAM_DECK = 20, 6, 10, 7, 20
LIM_HEROI, LIM_LACAIO, MAX_HEROIS, PORTA = 3, 4, 6, 5555
DECK_FILE = os.path.join(DIR, "deck_ordem_do_fluxo.json")
RNG = random.Random()          # toda aleatoriedade da partida passa por aqui (semente compartilhada no PvP)
LOG, HIST, PEND = [], [], []   # PEND: decisões pendentes (substituir lacaio / descartar carta)
KWD = {"Esquivo": "só pode ser bloqueado por esquivos", "Barreira": "anula o próximo dano",
       "Ataque Rápido": "bate primeiro; se matar, não sofre dano", "Esmagar": "dano excedente vai ao Fluxo",
       "Roubo de Vida": "dano causado cura seu Fluxo", "Letal": "qualquer dano que causa mata o alvo"}


def log(m): LOG.append(m); del LOG[:-8]; HIST.append(m)


class Fim(Exception): pass


def checar(j):
    if j.nexus <= 0: raise Fim(j)


def curar(j, n): j.nexus = min(NEXUS, j.nexus + n)


def slug(n):
    """Nome do arquivo de imagem de um lacaio: minúsculas, sem acento, espaços -> '_'."""
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    return "_".join("".join(c for c in n if c.isalnum() or c == " ").split())


def valor(u):  # avaliação grosseira usada pela IA
    return u.atk + u.hp + 2 * len(u.kw) + (2 if u.heroi else 0)


# ---------------------------------------------------------------- UNIDADES
class Unidade:
    nome = desc = img = ""; classe = "Lacaio"; custo = atk = hp = 0
    golpes = 1; heroi = False; token = False; cor = (80, 80, 100); kw0 = ()
    decl = False   # True = tem efeito 'ao declarar ataque' (acontece ANTES dos bloqueios)
    rock = False   # recebeu -1/-0 do Jesthar neste turno

    def __init__(s):
        s.maxhp = s.hp; s.dono = None; s.kills = 0; s.nivel = 1
        s.kw = set(s.kw0); s.assustado = False; s.pode_atacar = False

    @property
    def inimigo(s): return s.dono.oponente

    def copia(s): return type(s)()          # cópia "nova" (sem buffs) para o cemitério
    def ao_entrar(s): pass
    def inicio_turno(s): pass
    def ao_declarar(s): pass                # ao declarar o ataque, antes dos bloqueios
    def ao_atacar(s): pass                  # no início da resolução do combate
    def ao_golpe(s): pass                   # depois de cada golpe dado
    def ao_mesa(s): pass                    # sempre que algo entra na mesa do dono
    def ao_matar(s): pass
    def ao_sofrer(s, n=0): pass
    def ao_cair(s): return False            # True = sobreviveu (ex.: Fênix)
    def ao_morrer(s): pass                  # depois de removido da mesa
    def bonus(s, alvo): return 0
    def status(s): return ""


class Akkor(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Akkor Loch", "Bárbaro", 5, 5, 5, "akkor", True
    decl = True
    desc = ("FOGO: ao atacar, causa 1 de dano a TODOS os inimigos ANTES dos bloqueios. "
            "FÊNIX: ao cair, renasce uma vez com 2 de vida, causa 1 de dano a todos os inimigos de novo e ganha ESMAGAR.")
    renasceu = False

    def status(s): return "Fênix: já usada" if s.renasceu else "Fênix: disponível"

    def ao_declarar(s):
        log("Akkor incendeia o campo inimigo!")
        for u in list(s.inimigo.mesa): ferir(u, 1, s)

    def ao_cair(s):
        if s.renasceu: return False
        s.renasceu = True; s.hp = 2; s.kw.add("Esmagar"); log("Akkor renasce das cinzas com 2 de vida e Esmagar!")
        for u in list(s.inimigo.mesa): ferir(u, 1, s)
        return True


class Jesthar(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Jesthar", "Bardo", 3, 2, 3, "jesthar", True
    decl = True
    desc = ("ROCK: ao entrar, todos os inimigos recebem -1/-0. Ao atacar, 2 inimigos aleatórios recebem -1/-0. "
            "Se o ataque de um inimigo cair abaixo de 1, vira o REI DO ROCK: ao atacar, pode escolher quem o bloqueia "
            "entre os inimigos que receberam -1/-0 neste turno.")

    def status(s): return "Rei do Rock: escolhe o bloqueador" if s.nivel == 2 else "Nível 1: zere o ataque de um inimigo"

    def reduzir(s, u):
        novo = u.atk - 1; u.atk = max(0, novo); u.rock = True
        log(f"{u.nome} recebe -1/-0! ({u.atk} de ataque)")
        if novo < 1 and s.nivel == 1:
            s.nivel = 2; s.nome = "Jesthar, o Rei do Rock"; log("JESTHAR SUBIU DE NÍVEL! O Rei do Rock escolhe quem o bloqueia!")

    def ao_entrar(s):
        log("Jesthar toca um rock devastador!")
        for u in list(s.inimigo.mesa): s.reduzir(u)

    def ao_declarar(s):
        alvos = list(s.inimigo.mesa); log("Jesthar toca um solo de guitarra!")
        for u in RNG.sample(alvos, min(2, len(alvos))): s.reduzir(u)


class Ragnar(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Ragnar", "Patrulheiro", 4, 2, 3, "ragnar", True
    golpes = 2; golpeou = 0
    desc = ("GOLPE DUPLO: ataca primeiro, como se tivesse Ataque Rápido, e golpeia de novo na etapa de dano normal "
            "(não golpeia de novo se o alvo morrer no 1º golpe). NÍVEL 2: ao golpear 3 vezes, vira 3/4 e ganha CAÇA: "
            "+1 de dano contra alvos que já sofreram dano.")

    def status(s): return "Nível 2 - Caça ativa" if s.nivel == 2 else f"Golpes dados: {s.golpeou}/3"

    def bonus(s, alvo):
        if s.nivel < 2: return 0
        if alvo is None: return 1 if s.inimigo.nexus < NEXUS else 0
        return 1 if alvo.hp < alvo.maxhp else 0

    def ao_golpe(s):
        s.golpeou += 1
        if s.nivel == 1 and s.golpeou >= 3:
            s.nivel = 2; s.atk += 1; s.hp += 1; s.maxhp += 1; log("RAGNAR SUBIU DE NÍVEL! 3/4 e agora caça os feridos!")


class Zephyr(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Zephyr, o Pequeno", "Caçador de Monstros", 1, 2, 2, "zephyr", True
    desc = "CRIANÇA: começa 2/2. 1ª morte: +1/+2. NÍVEL 2: ao matar o 2º monstro, vira o Caçador Lendário 6/7 e ganha ESMAGAR."

    def status(s): return f"Nível {s.nivel}" + (f" - mortes: {s.kills}/2" if s.nivel == 1 else " (lendário)")

    def ao_matar(s):
        if s.kills == 1: s.atk += 1; s.hp += 2; s.maxhp += 2; log("Zephyr aprendeu com a caçada! +1/+2")
        elif s.kills == 2 and s.nivel == 1:
            s.nivel = 2; s.nome = "Zephyr, Caçador Lendário"; s.atk, s.hp, s.maxhp = 6, 7, 7; s.kw.add("Esmagar")
            log("ZEPHYR SUBIU DE NÍVEL! 6/7 com Esmagar")


class Keenan(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Keenan, o Bruxo", "Bruxo", 3, 4, 3, "keenan", True
    dano = 0
    desc = "BRUXO AGRESSIVO: 4/3. Ao receber 2 de dano (acumulado) vira BARDO (sem cura): sempre que ATACA, dá +1/+1 a todos os aliados."

    def status(s): return "Forma: Bardo (inspira o time ao atacar)" if s.nivel == 2 else f"Forma: Bruxo (dano recebido: {min(s.dano, 2)}/2)"

    def ao_sofrer(s, n=0):
        s.dano += n
        if s.nivel == 1 and s.dano >= 2:
            s.nivel = 2; s.nome = "Keenan, o Bardo"; s.classe = "Bardo"; s.atk = 2; s.maxhp = 7
            log("Keenan abandona a bruxaria e vira Bardo!")

    def ao_atacar(s):
        if s.nivel == 2:
            log("Keenan inspira o time ao atacar: +1/+1!")
            for u in s.dono.mesa:
                if u is not s: u.atk += 1; u.hp += 1; u.maxhp += 1


class Esqueleto(Unidade):
    classe = "Morto-vivo"; cor = (150, 150, 140); desc = "Morto-vivo invocado. Ao morrer, desaparece (não vai ao cemitério)."; token = True; img = "esqueleto"

    def __init__(s, nome="Esqueleto", atk=1, hp=1):
        s.nome, s.atk, s.hp = nome, atk, hp; super().__init__()


class Michele(Unidade):
    nome, classe, custo, atk, hp, img, heroi = "Michele", "Necromante", 4, 2, 4, "michele", True
    desc = ("INVOCAÇÃO: todo turno invoca um Esqueleto 1/1. NÍVEL 2: ao VER 3 esqueletos vivos no seu campo, "
            "vira a Rainha dos Ossos (3/6) e seus esqueletos passam a ser 2/2.")

    def esq(s): return sum(isinstance(u, Esqueleto) for u in s.dono.mesa) if s.dono else 0
    def status(s): return f"Nível {s.nivel} - esqueletos vivos: {s.esq()}" + ("/3" if s.nivel == 1 else "")

    def inicio_turno(s):
        e = Esqueleto("Esqueleto Ferrenho", 2, 2) if s.nivel == 2 else Esqueleto()
        log(f"Michele invoca {e.nome}!"); s.dono.invocar(e)

    def ao_mesa(s):
        if s.nivel == 1 and s.esq() >= 3:
            s.nivel = 2; s.nome = "Michele, Rainha dos Ossos"; s.atk, s.hp, s.maxhp = 3, s.hp + 2, 6
            log("MICHELE VIU 3 ESQUELETOS E SUBIU DE NÍVEL!")


def checar_mesa(j):
    for u in list(j.mesa): u.ao_mesa()


def efeito(u, cod):
    """Efeitos de lacaios: 'nome:n'. Usado em 'ao entrar' (bc) e 'ao cair' (ul)."""
    if not cod: return
    nome, _, n = cod.partition(":"); n = int(n or 1); d, o = u.dono, u.inimigo
    if nome == "cura": curar(d, n); log(f"{u.nome} cura {n} do Fluxo.")
    elif nome == "curaal":
        log(f"{u.nome} cura {n} de vida de seus aliados.")
        for x in d.mesa:
            if x is not u: x.hp = min(x.maxhp, x.hp + n)
    elif nome == "tiro":
        if o.mesa: ferir(RNG.choice(o.mesa), n, u)
    elif nome == "area":
        log(f"{u.nome} atinge todos os inimigos!")
        for x in list(o.mesa): ferir(x, n, u)
    elif nome == "compra":
        log(f"{u.nome}: {d.nome} compra {n} carta."); [d.comprar() for _ in range(n)]
    elif nome == "buff":
        al = [x for x in d.mesa if x is not u]
        if al:
            x = RNG.choice(al); x.atk += n; x.hp += n; x.maxhp += n; log(f"{u.nome} inspira {x.nome}: +{n}/+{n}")
    elif nome == "grito":
        log(f"{u.nome} lidera o time: +{n} de ataque!")
        for x in d.mesa:
            if x is not u: x.atk += n
    elif nome == "invoca":
        for _ in range(n): d.invocar(Esqueleto())
    elif nome == "nexus": o.nexus -= n; log(f"{u.nome} causa {n} de dano ao Fluxo de {o.nome}!"); checar(o)


class Lacaio(Unidade):
    def __init__(s, nome, custo, atk, hp, kw, desc, bc, cor, ul=None):
        s.args = (nome, custo, atk, hp, kw, desc, bc, cor, ul)
        s.nome, s.custo, s.atk, s.hp, s.kw0, s.desc, s.bc, s.cor, s.ul = s.args
        s.img = slug(s.nome); super().__init__()

    def copia(s): return Lacaio(*s.args)
    def ao_entrar(s): efeito(s, s.bc)
    def ao_morrer(s): efeito(s, s.ul)


HEROIS = [Akkor, Jesthar, Ragnar, Zephyr, Keenan, Michele]
# (nome, custo, atk, hp, palavras-chave, descrição, ao entrar, cor, ao cair)
LACAIOS = [
    ("Demônio do Bacanal", 1, 1, 1, ("Esquivo",), "Pequeno, esguio e nojento.", None, (90, 130, 90)),
    ("Grifada de Ouro", 2, 2, 3, ("Barreira",), "Guarda real de Goldcrest.", None, (120, 120, 150)),
    ("Clérigo de Bahamut", 2, 2, 2, (), "Ao entrar: cura 1 de vida de todos os aliados.", "curaal:1", (200, 200, 120)),
    ("Kobold do Rio", 3, 3, 2, ("Ataque Rápido",), "Embosca e da o primeiro golpe.", None, (150, 100, 60)),
    ("Arqueiro hobgoblin", 3, 2, 2, (), "Ao entrar: 2 de dano em um inimigo aleatório.", "tiro:2", (110, 70, 130)),
    ("Vampiro Menor", 4, 3, 3, ("Roubo de Vida",), "Alimenta-se do Fluxo alheio.", None, (150, 40, 60)),
    ("Demônio Gorila", 5, 5, 4, ("Esmagar",), "Esmaga tudo que o bloqueia.", None, (170, 80, 40)),
    ("Massa de mortos vivos", 7, 7, 7, ("Barreira",), "Uma montanha que anda.", None, (100, 100, 90)),
    ("Goblin Batedor", 1, 1, 1, (), "Ao entrar: compra 1 carta.", "compra:1", (90, 140, 70)),
    ("Cultista Necromante", 2, 2, 2, (), "Ao cair: invoca um Esqueleto 1/1.", None, (90, 40, 100), "invoca:1"),
    ("Goblin Kamikaze", 2, 3, 1, (), "Ao cair: 2 de dano ao Fluxo inimigo.", None, (180, 110, 40), "nexus:2"),
    ("Guarda de Sunspire", 3, 2, 3, (), "Ao entrar: +1/+1 em um aliado aleatório.", "buff:1", (190, 150, 90)),
    ("Assassino", 3, 4, 2, ("Esquivo",), "Ninguém o vê chegando.", None, (50, 50, 70)),
    ("Capitão da Guarda", 4, 3, 4, (), "Ao entrar: todos os aliados ganham +1 de ataque.", "grito:1", (100, 130, 180)),
    ("Mago de Batalha", 4, 3, 3, (), "Ao entrar: 1 de dano a TODOS os inimigos.", "area:1", (80, 100, 200)),
    ("Troll da Montanha", 5, 4, 6, (), "Grande, teimoso e muito mal-cheiroso.", None, (110, 130, 90)),
    ("Dragão Filhote", 6, 5, 5, (), "Ao entrar: 3 de dano em um inimigo aleatório.", "tiro:3", (190, 60, 50)),
    ("Lich Menor", 6, 4, 4, (), "Ao entrar: invoca 2 Esqueletos 1/1.", "invoca:2", (110, 160, 150)),
]
FAB = {H.__name__: H for H in HEROIS}
for _m in LACAIOS: FAB[_m[0]] = (lambda m=_m: Lacaio(*m))
ORDEM = [H.__name__ for H in HEROIS] + [m[0] for m in LACAIOS]   # ordem do catálogo
EH_HEROI = {i: i in {H.__name__ for H in HEROIS} for i in ORDEM}


def lim_carta(i): return LIM_HEROI if EH_HEROI[i] else LIM_LACAIO


def n_herois(d): return sum(n for i, n in d.items() if EH_HEROI.get(i))


def deck_valido(d):
    try: return (isinstance(d, dict) and sum(d.values()) == TAM_DECK
                 and all(i in FAB and isinstance(n, int) and 0 < n <= lim_carta(i) for i, n in d.items())
                 and n_herois(d) <= MAX_HEROIS)
    except TypeError: return False


def deck_padrao():
    d = {"Akkor": 2, "Jesthar": 2}
    for m in LACAIOS[:8]: d[m[0]] = 2
    return d


def deck_aleatorio():
    d = {h.__name__: 2 for h in RNG.sample(HEROIS, 2)}
    while sum(d.values()) < TAM_DECK:
        i = RNG.choice([x for x in ORDEM if not EH_HEROI[x]])
        if d.get(i, 0) < LIM_LACAIO: d[i] = d.get(i, 0) + 1
    return d


def expandir(d): return [i for i, n in sorted(d.items()) for _ in range(n)]


def carregar_deck():
    try:
        with open(DECK_FILE, encoding="utf-8") as f: d = json.load(f)
        if deck_valido(d): return d
        if isinstance(d, dict):
            r = {i: n for i, n in d.items() if i in FAB and isinstance(n, int) and 0 < n <= lim_carta(i)}
            while n_herois(r) > MAX_HEROIS: i = next(x for x in r if EH_HEROI[x]); r[i] -= 1; r = {k: v for k, v in r.items() if v}
            return r
    except (OSError, ValueError): pass
    return deck_padrao()


def salvar_deck(d):
    try:
        with open(DECK_FILE, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    except OSError: pass


# ---------------------------------------------------------------- COMBATE
def ferir(alvo, n, fonte=None):
    if n <= 0 or alvo not in alvo.dono.mesa: return
    if "Barreira" in alvo.kw:
        alvo.kw.discard("Barreira"); log(f"A barreira de {alvo.nome} absorveu o dano!"); return
    if fonte and "Roubo de Vida" in fonte.kw: curar(fonte.dono, n)
    if fonte and "Letal" in fonte.kw: n = max(n, alvo.hp)
    alvo.hp -= n
    if alvo.hp > 0: alvo.ao_sofrer(n); return
    if alvo.ao_cair(): return
    d = alvo.dono; d.mesa.remove(alvo)
    log(f"{alvo.nome} caiu!"); d.enterrar(alvo)
    if fonte:
        fonte.kills += 1
        if fonte.hp > 0 and fonte in fonte.dono.mesa: fonte.ao_matar()
    alvo.ao_morrer()


def atacar(a, alvo):
    a.ao_atacar()
    for i in range(a.golpes):
        if a not in a.dono.mesa: break
        o = a.inimigo
        if alvo is None:
            d = a.atk + a.bonus(None); o.nexus -= d
            if "Roubo de Vida" in a.kw: curar(a.dono, d)
            log(f"{a.nome} acerta o Fluxo por {d}! ({o.nexus})"); checar(o)
        else:
            if alvo not in o.mesa: break
            d = a.atk + a.bonus(alvo); hp0 = alvo.hp; bar = "Barreira" in alvo.kw
            contra = alvo.atk if i == a.golpes - 1 else 0   # só revida na etapa de dano normal (último golpe)
            log(f"{a.nome} golpeia {alvo.nome} ({d})")
            ferir(alvo, d, a)
            if "Esmagar" in a.kw and not bar and d > hp0:
                o.nexus -= d - hp0; log(f"Esmagar! {d - hp0} no Fluxo."); checar(o)
            if contra and (alvo in o.mesa or "Ataque Rápido" not in a.kw): ferir(a, contra, alvo)
        if a in a.dono.mesa: a.ao_golpe()


def pode_bloquear(b, a):
    return not b.assustado and ("Esquivo" not in a.kw or "Esquivo" in b.kw)


def bloqueios_ia(d, atacantes, fora=()):
    livres, res = [u for u in d.mesa if u not in fora], {}
    total = sum(x.atk * x.golpes for x in atacantes)
    for a in sorted(atacantes, key=lambda x: -x.atk * x.golpes):
        L = [u for u in livres if pode_bloquear(u, a)]
        if not L: continue
        dano = a.atk * a.golpes
        ideal = [u for u in L if u.hp > dano and u.atk >= a.hp]
        troca = [u for u in L if u.atk >= a.hp and u.custo <= a.custo]
        if ideal: b = ideal[0]
        elif d.nexus <= total + 3: b = max(L, key=lambda u: u.hp)
        elif troca: b = troca[0]
        else: continue
        res[a] = b; livres.remove(b)
    return res


def resolver(j, atacantes, bl):
    o = j.oponente
    for a in atacantes:
        a.pode_atacar = False
        if a not in j.mesa: continue
        b = bl.get(a)
        atacar(a, b if b in o.mesa else None)


# ---------------------------------------------------------------- JOGADOR / PENDÊNCIAS
class Jogador:
    def __init__(s, nome, ctrl, deck_ids):   # ctrl: "local" | "remoto" | "ia"
        s.nome, s.ctrl, s.nexus = nome, ctrl, NEXUS
        s.deck = [FAB[i]() for i in deck_ids]; RNG.shuffle(s.deck)
        s.mao, s.mesa, s.cemit, s.mana, s.turnos, s.oponente = [], [], [], 0, 0, None

    def enterrar(s, u):
        """Manda uma carta ao cemitério (fichas/summons simplesmente deixam de existir)."""
        if not u.token: s.cemit.append(u.copia())

    def comprar(s):
        if not s.deck and s.cemit:
            s.deck, s.cemit = s.cemit, []; RNG.shuffle(s.deck)
            log(f"{s.nome}: o cemitério foi embaralhado de volta ao deck ({len(s.deck)} cartas).")
        if not s.deck: s.nexus -= 2; log(f"{s.nome}: sem cartas, -2 de Fluxo!"); checar(s); return
        s.mao.append(s.deck.pop())
        if len(s.mao) > MAX_MAO:
            PEND.append({"t": "desc", "j": s}); log(f"{s.nome}: mão acima de {MAX_MAO}, é preciso descartar!"); avancar_pend()

    def jogar(s, c):
        s.mana -= c.custo; s.mao.remove(c); log(f"{s.nome} joga {c.nome}"); s.invocar(c)

    def invocar(s, u):
        """Coloca u na mesa; com a mesa cheia, o dono escolhe: substituir um lacaio ou matar o novo."""
        u.dono = s
        if len(s.mesa) < MAX_MESA: s.entrar(u)
        else: PEND.append({"t": "invoc", "j": s, "u": u}); log(f"Mesa cheia! {s.nome} decide o destino de {u.nome}."); avancar_pend()

    def entrar(s, u): s.mesa.append(u); u.ao_entrar(); checar_mesa(s)


def resolver_pend(esc):
    h = PEND.pop(0); j = h["j"]
    if h["t"] == "invoc":
        u = h["u"]
        if 0 <= esc < len(j.mesa):
            v = j.mesa[esc]; log(f"{u.nome} substitui {v.nome}!"); j.enterrar(v); j.mesa[esc] = u; u.ao_entrar(); checar_mesa(j)
        elif len(j.mesa) < MAX_MESA: j.entrar(u)
        else: log(f"{u.nome} foi morto."); j.enterrar(u)
    elif j.mao:
        c = j.mao.pop(min(max(esc, 0), len(j.mao) - 1)); log(f"{j.nome} descarta {c.nome}."); j.enterrar(c)


def avancar_pend():
    """Resolve pendências que não dependem de ninguém (sobrou espaço / IA decide sozinha)."""
    while PEND:
        h = PEND[0]; j = h["j"]
        if h["t"] == "invoc" and len(j.mesa) < MAX_MESA: PEND.pop(0); j.entrar(h["u"])
        elif h["t"] == "desc" and len(j.mao) <= MAX_MAO: PEND.pop(0)
        elif j.ctrl == "ia":
            if h["t"] == "invoc":
                w = min(j.mesa, key=valor); resolver_pend(j.mesa.index(w) if valor(h["u"]) > valor(w) else -1)
            else:
                resolver_pend(j.mao.index(min(j.mao, key=lambda c: valor(c) - (8 if c.heroi and any(type(x) is type(c) for x in j.mesa) else 0))))
        else: break


def inicio_turno(j):
    j.turnos += 1; j.mana = min(MAX_MANA, j.turnos)
    for p in (j, j.oponente):
        for u in p.mesa: u.rock = False
    for u in j.mesa: u.assustado = False; u.pode_atacar = True
    j.comprar()
    for u in list(j.mesa): u.inicio_turno()


def erro_carta(j, c):
    if c.custo > j.mana: return "Mana insuficiente!"
    if c.heroi and any(type(u) is type(c) for u in j.mesa): return f"{type(c).nome} já está em campo (1 de cada herói)!"


# ---------------------------------------------------------------- REDE (PvP)
ALF = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def ip_local():
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); so.connect(("8.8.8.8", 80)); ip = so.getsockname()[0]; so.close(); return ip
    except OSError: return "127.0.0.1"


def codificar(ip):
    n = int.from_bytes(socket.inet_aton(ip), "big"); t = ""
    for _ in range(7): t = ALF[n % 32] + t; n //= 32
    return t[:4] + "-" + t[4:]


def decodificar(t):
    t = t.strip()
    if "." in t or ":" in t:
        h, _, p = t.lower().partition(":"); return h, int(p) if p else PORTA
    n = 0
    for ch in t.upper().replace("-", "").replace(" ", ""): n = n * 32 + ALF.index(ch)
    if n >= 2 ** 32: raise ValueError
    return socket.inet_ntoa(n.to_bytes(4, "big")), PORTA


class Rede:
    """Conexão TCP simples, mensagens JSON (uma por linha). Leitura em thread -> fila q."""
    def __init__(s): s.sock = s.srv = s.erro = None; s.estado = "novo"; s.q = queue.Queue(); s.fechado = False

    def hospedar(s, porta):
        try:
            s.srv = socket.socket(); s.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.srv.bind(("", porta)); s.srv.listen(1)
        except OSError as e: s.estado, s.erro = "erro", f"Não foi possível abrir a porta {porta}: {e.strerror or e}"; return
        s.estado = "ouvindo"; threading.Thread(target=s._aceitar, daemon=True).start()

    def _aceitar(s):
        try: c, _ = s.srv.accept(); s.srv.close()
        except OSError: return
        s._ativar(c)

    def entrar(s, host, porta):
        s.estado = "conectando"

        def go():
            try: c = socket.create_connection((host, porta), timeout=8); c.settimeout(None)
            except OSError as e: s.estado, s.erro = "erro", f"Não consegui conectar em {host}:{porta} ({e.strerror or e})"; return
            s._ativar(c)
        threading.Thread(target=go, daemon=True).start()

    def _ativar(s, c):
        c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); s.sock = c; s.estado = "ok"
        threading.Thread(target=s._ler, daemon=True).start()

    def _ler(s):
        buf = b""
        try:
            while True:
                d = s.sock.recv(4096)
                if not d: break
                buf += d
                while b"\n" in buf:
                    l, buf = buf.split(b"\n", 1)
                    try: m = json.loads(l)
                    except ValueError: continue
                    if isinstance(m, dict): s.q.put(m)
        except OSError: pass
        if not s.fechado: s.q.put({"k": "_desc"})

    def enviar(s, obj):
        try: s.sock.sendall((json.dumps(obj) + "\n").encode())
        except (OSError, AttributeError): s.q.put({"k": "_desc"})

    def fechar(s):
        s.fechado = True
        for x in (s.sock, s.srv):
            try: x.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError): pass
            try: x.close()
            except (OSError, AttributeError): pass


# ---------------------------------------------------------------- INTERFACE
class App:
    def __init__(s):
        pygame.init(); s.tela = pygame.display.set_mode((1280, 760))
        pygame.display.set_caption("Ordem do Fluxo"); s.rel = pygame.time.Clock()
        s.fontes, s.imgs = {}, {}; s.fase = "menu"; s.msg = ""
        s.modelos = {i: FAB[i]() for i in ORDEM}; s.deck = carregar_deck()
        s.B1, s.B2 = pygame.Rect(1020, 655, 240, 42), pygame.Rect(1020, 707, 240, 42)
        s.rede = None; s.papel = 0; s.seed = 0; s.hello = False; s.entrada = ""; s.codigo = ""; s.ip = ""
        s.J, s.eu, s.op = [], None, None; s.zerar_partida()
        s.vol, s.musica_ok, s.arrasta = .3, False, False; s.iniciar_musica()

    # --- música e volume
    def iniciar_musica(s):
        for d in (os.path.join(DIR, "assets"), DIR):
            for e in (".ogg", ".mp3", ".wav"):
                p = os.path.join(d, "musica" + e)
                if not os.path.exists(p): continue
                try:
                    if not pygame.mixer.get_init(): pygame.mixer.init()
                    pygame.mixer.music.load(p); pygame.mixer.music.set_volume(s.vol); pygame.mixer.music.play(-1)
                    s.musica_ok = True; return
                except (pygame.error, OSError): pass

    def r_vol(s): return pygame.Rect(1075, 641, 145, 10) if s.fase not in ("menu", "deck", "pvp", "host", "join") else pygame.Rect(95, 738, 150, 10)

    def set_vol(s, v):
        s.vol = min(1.0, max(0.0, v))
        if s.musica_ok:
            try: pygame.mixer.music.set_volume(s.vol)
            except pygame.error: pass

    def desenhar_vol(s):
        r = s.r_vol(); T = s.tela; cor = (230, 190, 80) if s.musica_ok else (120, 120, 130)
        pygame.draw.rect(T, (60, 55, 70), r, border_radius=5)
        pygame.draw.rect(T, (150, 110, 30) if s.musica_ok else (90, 90, 100), (r.x, r.y, int(r.w * s.vol), r.h), border_radius=5)
        pygame.draw.circle(T, cor, (r.x + int(r.w * s.vol), r.centery), 8)
        s.txt("Música" if s.musica_ok else "Sem música", 13, cor, (r.x - 62, r.y - 2)); s.txt(f"{round(s.vol * 100)}%", 13, cor, (r.right + 14, r.y - 2))

    def zerar_partida(s):
        s.vez, s.sub, s.atacantes, s.pares, s.podebl = 0, "main", [], {}, False
        s.sel, s.bsel, s.bl_tmp, s.res, s.perdedor, s.motivo = [], None, {}, None, None, ""
        s.combatido, s.forcado, s.rei, s.efeito_decl = False, {}, None, False   # 1 combate por turno / bloqueio forçado

    # --- helpers de desenho
    def f(s, sz, b=False):
        k = (max(8, int(sz)), b)
        if k not in s.fontes: s.fontes[k] = pygame.font.SysFont("arial,helvetica,dejavusans", k[0], b)
        return s.fontes[k]

    def txt(s, t, sz, col, pos, c=False, b=False):
        im = s.f(sz, b).render(t, True, col)
        r = im.get_rect(center=pos) if c else im.get_rect(topleft=pos); s.tela.blit(im, r); return r

    @staticmethod
    def quebra(f, t, w):
        ls, l = [], ""
        for p in t.split():
            if l and f.size(l + " " + p)[0] > w: ls.append(l); l = p
            else: l = (l + " " + p).strip()
        return ls + [l]

    def img(s, k, size):
        key = (k, size)
        if key not in s.imgs:
            im = None
            for p in [os.path.join(d, k + e) for d in (os.path.join(DIR, "assets"), os.path.join(DIR, "assets", "lacaios"), DIR) for e in (".png", ".jpg", ".jpeg", ".webp")]:
                if os.path.exists(p):
                    im = pygame.image.load(p).convert(); iw, ih = im.get_size()
                    sc = max(size[0] / iw, size[1] / ih)
                    im = pygame.transform.smoothscale(im, (int(iw * sc) + 1, int(ih * sc) + 1))
                    out = pygame.Surface(size); out.blit(im, ((size[0] - im.get_width()) // 2, 0)); im = out; break
            s.imgs[key] = im
        return s.imgs[key]

    def carta(s, u, r, borda=None):
        T, k = s.tela, r.w / 104; m = max(2, int(4 * k))
        pygame.draw.rect(T, (30, 26, 38), r, border_radius=int(8 * k))
        art = pygame.Rect(r.x + m, r.y + m, r.w - 2 * m, int(r.h * .52))
        im = s.img(u.img, art.size) if u.img else None
        if im: T.blit(im, art)
        else:
            pygame.draw.rect(T, u.cor, art); s.txt(u.nome[0], 42 * k, (255, 255, 255), art.center, True, True)
        pygame.draw.rect(T, borda or ((220, 180, 60) if u.heroi else (110, 110, 130)), r,
                         4 if borda else 2, border_radius=int(8 * k))
        y = art.bottom + int(9 * k)
        for l in s.quebra(s.f(11 * k, True), u.nome, r.w - 2 * m)[:2]:
            s.txt(l, 11 * k, (240, 235, 220), (r.centerx, y), True, True); y += int(12 * k)
        s.txt(", ".join(sorted(u.kw)) or u.classe, 9 * k, (150, 200, 255), (r.centerx, y + int(3 * k)), True)
        for (cx, cy), col, v in (((r.x + 15 * k, r.y + 15 * k), (40, 90, 200), u.custo),
                                 ((r.x + 16 * k, r.bottom - 16 * k), (210, 170, 30), u.atk),
                                 ((r.right - 16 * k, r.bottom - 16 * k), (190, 40, 40), u.hp)):
            pygame.draw.circle(T, col, (int(cx), int(cy)), int(13 * k)); pygame.draw.circle(T, (0, 0, 0), (int(cx), int(cy)), int(13 * k), 2)
            s.txt(str(v), 15 * k, (255, 255, 255), (cx, cy), True, True)

    def botao(s, r, t, ativo=True, sz=20):
        pygame.draw.rect(s.tela, (150, 110, 30) if ativo else (60, 55, 60), r, border_radius=8)
        s.txt(t, sz, (255, 255, 255) if ativo else (150, 150, 150), r.center, True, True)

    # --- layout do jogo
    def r_mesa(s, j, i):
        n = len(j.mesa); x0 = (1000 - n * 112) // 2; u = j.mesa[i]
        r = pygame.Rect(x0 + i * 112, 45 if j is s.op else 265, 104, 148)
        if j is s.op and s.sub == "bloq" and u in s.atacantes: r.y += 45
        if j is s.eu and (u in s.sel or (u in s.atacantes and s.sub in ("bloq", "rev", "forcar"))): r.y -= 35
        return r

    def r_mao(s, i):
        n = len(s.eu.mao); return pygame.Rect((1000 - n * 122) // 2 + i * 122, 585, 116, 164)

    def alvos(s):
        L = [(u, s.r_mesa(s.op, i), "op") for i, u in enumerate(s.op.mesa)]
        L += [(u, s.r_mesa(s.eu, i), "eu") for i, u in enumerate(s.eu.mesa)]
        return L + [(u, s.r_mao(i), "mao") for i, u in enumerate(s.eu.mao)]

    # ------------------------------------------------------------ INÍCIO DE PARTIDA
    def novo_jogo(s, decks, ctrls, nomes, seed):
        RNG.seed(seed); LOG.clear(); HIST.clear(); PEND.clear(); s.zerar_partida()
        s.J = [Jogador(nomes[i], ctrls[i], decks[i]) for i in (0, 1)]
        s.J[0].oponente, s.J[1].oponente = s.J[1], s.J[0]
        s.eu = next(j for j in s.J if j.ctrl == "local"); s.op = s.eu.oponente
        s.fase = "jogo"
        try:
            for p in s.J:
                for _ in range(4): p.comprar()
            inicio_turno(s.J[0]); avancar_pend()
        except Fim as f: s.perdedor = f.args[0]

    def iniciar_ia(s):
        s.novo_jogo((expandir(s.deck), expandir(deck_aleatorio())), ("local", "ia"), ("Você", "Mestre Sombrio"), random.randrange(2 ** 31))

    def iniciar_pvp(s, dop, seed):
        host = s.papel == 0; a, b = expandir(s.deck), expandir(dop)
        s.novo_jogo((a, b) if host else (b, a), ("local", "remoto") if host else ("remoto", "local"),
                    ("Você", "Oponente") if host else ("Oponente", "Você"), seed)

    def fechar_rede(s):
        if s.rede: s.rede.fechar()
        s.rede = None

    # ------------------------------------------------------------ REGRAS DE TURNO (estado compartilhado)
    def decisor(s):
        att = s.J[s.vez]; return att if att.oponente.ctrl == "ia" else att.oponente

    def ator(s, k):
        """Quem pode executar a ação k agora (None = ninguém)."""
        if PEND:
            h = PEND[0]; return h["j"] if k == {"invoc": "sub", "desc": "desc"}[h["t"]] else None
        att = s.J[s.vez]
        if s.sub == "main" and k in ("jogar", "atq", "fim"): return None if (k == "atq" and s.combatido) else att
        if s.sub == "forcar" and k == "forcar": return att
        if s.sub == "bloq" and k == "bloq": return att.oponente
        if s.sub == "rev" and k in ("confirma", "refazer"): return s.decisor()

    def emitir(s, a):
        """Ação do jogador local: valida, envia ao oponente (PvP) e aplica."""
        if s.perdedor is not None or s.ator(a["k"]) is not s.eu: return
        if s.rede: s.rede.enviar(a)
        s.executar(a)

    def executar(s, a):
        try: s.aplicar(a)
        except Fim as f: s.perdedor = f.args[0]

    def aplicar(s, a):
        k = a["k"]; att = s.J[s.vez]; dfn = att.oponente
        if k in ("sub", "desc"): resolver_pend(int(a["i"]))
        elif k == "jogar":
            c = att.mao[a["i"]]
            if not erro_carta(att, c): att.jogar(c)
        elif k == "atq":
            sel = []
            for i in a["l"]:
                u = att.mesa[i]
                if u.pode_atacar and u not in sel: sel.append(u)
            if sel and not s.combatido: s.declarar(sel)
        elif k == "forcar":
            i = int(a["i"])
            if s.rei and 0 <= i < len(dfn.mesa) and dfn.mesa[i].rock and pode_bloquear(dfn.mesa[i], s.rei):
                s.forcado[s.rei] = dfn.mesa[i]; log(f"{s.rei.nome} escolhe {dfn.mesa[i].nome} como seu bloqueador!")
            s.seguir()
        elif k == "bloq":
            s.pares, usados = dict(s.forcado), list(s.forcado.values())
            for ai, bi in a["m"]:
                at, b = s.atacantes[ai], dfn.mesa[bi]
                if at in s.forcado or b in usados: continue
                if pode_bloquear(b, at): s.pares[at] = b; usados.append(b)
            s.sub = "rev"
        elif k == "refazer":
            if s.decisor() is dfn:
                if not s.podebl: return
                s.sub, s.pares, s.bl_tmp, s.bsel = "bloq", dict(s.forcado), dict(s.forcado), None
            else:
                if s.efeito_decl: return          # efeito ao atacar (Akkor/Jesthar) já aconteceu: ataque confirmado
                s.sel = [u for u in s.atacantes if u in att.mesa and u.pode_atacar]
                s.atacantes, s.pares, s.sub = [], {}, "main"
        elif k == "confirma":
            i0 = len(HIST); atq, pares = s.atacantes, s.pares
            s.atacantes, s.pares, s.sub, s.combatido, s.forcado = [], {}, "main", True, {}
            try: resolver(att, atq, pares)
            finally: s.res = (att, atq, pares, HIST[i0:])
            if att.ctrl == "ia": s.passar_turno()
        elif k == "fim": s.passar_turno()
        avancar_pend()

    def declarar(s, sel):
        att = s.J[s.vez]; d = att.oponente
        log(f"{att.nome} ataca!")
        s.atacantes, s.pares, s.sel, s.bl_tmp, s.bsel, s.forcado, s.rei = list(sel), {}, [], {}, None, {}, None
        s.efeito_decl = any(a.decl for a in sel)
        for a in list(sel):                        # efeitos "ao atacar" acontecem ANTES dos bloqueios
            if a in att.mesa: a.ao_declarar()
        s.atacantes = [a for a in s.atacantes if a in att.mesa]
        if not s.atacantes:
            s.sub = "main"
            if att.ctrl == "ia": s.passar_turno()
            return
        s.rei = next((a for a in s.atacantes if isinstance(a, Jesthar) and a.nivel == 2), None)
        cand = [u for u in d.mesa if u.rock and pode_bloquear(u, s.rei)] if s.rei else []
        if cand and att.ctrl == "ia": s.forcado[s.rei] = min(cand, key=lambda u: (u.hp, -u.atk))
        elif cand: s.sub = "forcar"; return        # o atacante escolhe quem vai bloquear o Rei do Rock
        s.seguir()

    def seguir(s):
        """Depois dos efeitos de declaração: define os bloqueios (IA) ou abre a fase de bloqueio."""
        att = s.J[s.vez]; d = att.oponente; forc = list(s.forcado.values())
        outros = [a for a in s.atacantes if a not in s.forcado]
        s.podebl = any(pode_bloquear(b, a) for b in d.mesa if b not in forc for a in outros)
        s.pares, s.bl_tmp = dict(s.forcado), dict(s.forcado)
        if d.ctrl == "ia": s.pares.update(bloqueios_ia(d, outros, forc)); s.sub = "rev"
        else: s.sub = "bloq" if s.podebl else "rev"

    def passar_turno(s):
        s.vez = 1 - s.vez; s.sel = []; s.sub = "main"; s.combatido, s.forcado, s.rei = False, {}, None; j = s.J[s.vez]
        inicio_turno(j)
        if j.ctrl == "ia": s.turno_ia(j)

    def turno_ia(s, ia):
        op = ia.oponente; avancar_pend()
        for c in sorted(ia.mao, key=lambda c: -c.custo):
            if c in ia.mao and not erro_carta(ia, c) and (len(ia.mesa) < MAX_MESA or valor(c) > valor(min(ia.mesa, key=valor))): ia.jogar(c)
        bl = [u for u in op.mesa if not u.assustado]
        sel = [u for u in ia.mesa if u.pode_atacar and (not bl or u.hp > max(b.atk for b in bl) or RNG.random() < .35)]
        if sel: s.declarar(sel)
        else: s.passar_turno()

    # ------------------------------------------------------------ REDE: mensagens
    def rede_poll(s):
        r = s.rede
        if not r: return
        if s.fase in ("host", "join"):
            if r.estado == "erro": s.msg = r.erro; s.fechar_rede(); s.fase = "pvp" if s.fase == "host" else "join"; return
            if r.estado == "ok" and not s.hello:
                s.hello = True; m = {"k": "deck", "d": s.deck}
                if s.papel == 0: m["seed"] = s.seed
                r.enviar(m)
        while s.rede and not s.rede.q.empty(): s.receber(s.rede.q.get_nowait())

    def receber(s, m):
        k = m.get("k")
        if s.fase in ("host", "join"):
            if k == "_desc": s.msg = "A conexão caiu."; s.fechar_rede(); s.fase = "pvp"
            elif k == "deck":
                seed = m.get("seed", s.seed)
                if not deck_valido(m.get("d")) or not isinstance(seed, int):
                    s.msg = "O oponente enviou um deck inválido."; s.fechar_rede(); s.fase = "pvp"
                else: s.iniciar_pvp(m["d"], seed)
        elif s.fase == "jogo":
            if k == "_desc":
                if s.perdedor is None: s.perdedor, s.motivo = s.op, "O oponente desconectou."
            elif s.perdedor is None and isinstance(k, str) and s.ator(k) is s.op:
                try: s.executar(m)
                except (KeyError, IndexError, TypeError, ValueError): pass

    # ------------------------------------------------------------ CLIQUES
    def btn_menu(s, i): return pygame.Rect(490, 250 + i * 80, 300, 56)

    def clique(s, pos, botao=1):
        f = s.fase
        if botao == 1 and s.r_vol().inflate(16, 20).collidepoint(pos): s.arrasta = True; s.set_vol((pos[0] - s.r_vol().x) / s.r_vol().w); return
        if f == "menu": s.clique_menu(pos)
        elif f == "deck": s.clique_deck(pos, botao)
        elif f in ("pvp", "host", "join"): s.clique_pvp(pos)
        elif botao == 1: s.clique_jogo(pos)

    def clique_menu(s, pos):
        ok = sum(s.deck.values()) == TAM_DECK; s.msg = ""
        for i in range(4):
            if not s.btn_menu(i).collidepoint(pos): continue
            if i == 2: s.fase = "deck"
            elif i == 3: pygame.event.post(pygame.event.Event(pygame.QUIT))
            elif not ok: s.msg = f"Seu deck precisa ter exatamente {TAM_DECK} cartas ({sum(s.deck.values())}/{TAM_DECK}). Edite em CRIAR / EDITAR DECK."
            elif i == 0: s.iniciar_ia()
            else: s.fase = "pvp"

    def clique_pvp(s, pos):
        R = lambda y: pygame.Rect(490, y, 300, 56)
        if s.fase == "pvp":
            if R(250).collidepoint(pos):
                s.fechar_rede(); s.rede = Rede(); s.papel, s.hello, s.msg = 0, False, ""
                s.seed = random.randrange(1, 2 ** 31); s.ip = ip_local(); s.codigo = codificar(s.ip)
                s.rede.hospedar(PORTA); s.fase = "host"
                if s.rede.estado == "erro": s.msg = s.rede.erro; s.fechar_rede(); s.fase = "pvp"
            elif R(330).collidepoint(pos): s.fase, s.entrada, s.msg = "join", "", ""
            elif R(410).collidepoint(pos): s.fase, s.msg = "menu", ""
        elif s.fase == "host":
            if R(600).collidepoint(pos): s.fechar_rede(); s.fase, s.msg = "pvp", ""
        elif s.fase == "join":
            if R(380).collidepoint(pos): s.tentar_entrar()
            elif R(450).collidepoint(pos): s.fechar_rede(); s.fase, s.msg = "pvp", ""

    def tentar_entrar(s):
        if s.rede and s.rede.estado == "conectando": return
        try: host, porta = decodificar(s.entrada)
        except ValueError: s.msg = "Código inválido."; return
        s.fechar_rede(); s.rede = Rede(); s.papel, s.hello = 1, False; s.msg = f"Conectando em {host}..."; s.rede.entrar(host, porta)

    def clique_jogo(s, pos):
        if s.perdedor is not None: s.fase = "menu"; s.fechar_rede(); return
        if s.res:
            if s.B1.collidepoint(pos): s.res = None
            return
        eu = s.eu
        if PEND:
            h = PEND[0]
            if h["j"] is not eu: return
            if h["t"] == "invoc":
                if s.B1.collidepoint(pos): s.emitir({"k": "sub", "i": -1})
                for i in range(len(eu.mesa)):
                    if s.r_mesa(eu, i).collidepoint(pos): s.emitir({"k": "sub", "i": i}); return
            else:
                for i in range(len(eu.mao)):
                    if s.r_mao(i).collidepoint(pos): s.emitir({"k": "desc", "i": i}); return
            return
        att = s.J[s.vez]
        if s.sub == "main" and att is eu:
            for i, u in enumerate(eu.mao):
                if s.r_mao(i).collidepoint(pos):
                    e = erro_carta(eu, u)
                    if e: log(e)
                    else: s.emitir({"k": "jogar", "i": i})
                    return
            for i, u in enumerate(eu.mesa):
                if s.r_mesa(eu, i).collidepoint(pos):
                    if u.pode_atacar and not s.combatido: s.sel.remove(u) if u in s.sel else s.sel.append(u)
                    return
            if s.B1.collidepoint(pos) and s.sel and not s.combatido: s.emitir({"k": "atq", "l": [eu.mesa.index(u) for u in s.sel if u in eu.mesa]})
            elif s.B2.collidepoint(pos): s.emitir({"k": "fim"})
        elif s.sub == "forcar" and att is eu:
            if s.B1.collidepoint(pos): s.emitir({"k": "forcar", "i": -1}); return
            for i, u in enumerate(s.op.mesa):
                if u.rock and s.r_mesa(s.op, i).collidepoint(pos): s.emitir({"k": "forcar", "i": i}); return
        elif s.sub == "bloq" and att.oponente is eu:
            for u in eu.mesa:
                if s.r_mesa(eu, eu.mesa.index(u)).collidepoint(pos):
                    if not u.assustado and u not in s.forcado.values(): s.bsel = u
                    return
            for u in att.mesa:
                if u in s.atacantes and u not in s.forcado and s.r_mesa(att, att.mesa.index(u)).collidepoint(pos):
                    if s.bsel and pode_bloquear(s.bsel, u):
                        s.bl_tmp = {a: b for a, b in s.bl_tmp.items() if b is not s.bsel}; s.bl_tmp[u] = s.bsel; s.bsel = None
                    return
            if s.B1.collidepoint(pos):
                s.emitir({"k": "bloq", "m": [[s.atacantes.index(a), eu.mesa.index(b)] for a, b in s.bl_tmp.items()]})
            elif s.B2.collidepoint(pos): s.bl_tmp, s.bsel = dict(s.forcado), None
        elif s.sub == "rev" and s.decisor() is eu:
            if s.B1.collidepoint(pos): s.emitir({"k": "confirma"})
            elif s.B2.collidepoint(pos) and s.pode_refazer(): s.emitir({"k": "refazer"})

    # ------------------------------------------------------------ ARENA (revisão / resultado)
    def pode_refazer(s):
        att = s.J[s.vez]; return (not s.efeito_decl) if att is s.eu else s.podebl

    def ctx(s):
        if s.res: return s.res[:3]
        return (s.J[s.vez], s.atacantes, s.pares)

    def arena_rects(s, i):
        j, atq, bl = s.ctx(); x = (1000 - len(atq) * 130) // 2 + i * 130 + 13
        ya, yb = (270, 85) if j is s.eu else (85, 270)
        return pygame.Rect(x, ya, 104, 148), pygame.Rect(x, yb, 104, 148)

    def arena(s):
        j, atq, bl = s.ctx(); out = []
        for i, a in enumerate(atq):
            ra, rb = s.arena_rects(i); out.append((a, ra, i))
            if bl.get(a): out.append((bl[a], rb, i))
        return out

    def morto(s, r):
        ov = pygame.Surface(r.size, pygame.SRCALPHA); ov.fill((0, 0, 0, 175)); s.tela.blit(ov, r.topleft)
        s.txt("CAIU", 24, (230, 70, 70), r.center, True, True)

    def arena_desenhar(s):
        T = s.tela; j, atq, bl = s.ctx(); o = j.oponente; res = bool(s.res)
        ov = pygame.Surface((980, 515), pygame.SRCALPHA); ov.fill((10, 8, 16, 245)); T.blit(ov, (10, 36))
        pygame.draw.rect(T, (120, 90, 40), (10, 36, 980, 515), 2, border_radius=8)
        nb = sum(1 for a in atq if bl.get(a))
        tit = (f"Você ataca! {o.nome} bloqueou {nb} de {len(atq)}." if j is s.eu
               else f"{j.nome} ataca! Você bloqueou {nb} de {len(atq)}.")
        s.txt(("RESULTADO - " if res else "COMBATE - ") + tit, 22, (230, 190, 80), (500, 58), True, True)
        ya = s.arena_rects(0)[0].y if atq else 270
        s.txt("ATACANTES", 13, (255, 160, 70), (20, ya + 70)); s.txt("DEFENSORES", 13, (120, 180, 255), (20, (355 - ya) + 70))
        for i, a in enumerate(atq):
            ra, rb = s.arena_rects(i); b = bl.get(a); cx = ra.centerx
            if b:
                s.carta(b, rb, (80, 160, 255)); s.txt("FORÇADO" if s.forcado.get(a) is b else "BLOQUEADO", 13, (120, 180, 255), (cx, 251), True, True)
                pygame.draw.line(T, (80, 160, 255), (cx, 233), (cx, 270), 3)
            else:
                pygame.draw.rect(T, (110, 90, 100), rb, 2, border_radius=8)
                s.txt("SEM BLOQUEIO", 13, (230, 120, 120), (cx, rb.centery - 8), True, True)
                s.txt("atinge o Fluxo", 13, (230, 120, 120), (cx, rb.centery + 10), True)
            s.carta(a, ra, (255, 140, 40))
            if res:
                for u, r in ((a, ra), (b, rb)):
                    if u and u not in u.dono.mesa: s.morto(r)
        if res:
            for k, l in enumerate(s.res[3][:10]): s.txt(l, 14, (210, 210, 225), (30 + (k // 5) * 480, 448 + (k % 5) * 20))
        elif s.decisor() is s.eu:
            s.txt("Revise as defesas e confirme o combate." + (" - ou use REFAZER para escolher de novo." if s.pode_refazer() else " (REFAZER indisponível: um efeito ao atacar já ocorreu.)"), 16, (200, 200, 210), (500, 480), True)
        else: s.txt("Aguardando o oponente confirmar o combate...", 16, (200, 200, 210), (500, 480), True)

    # ------------------------------------------------------------ TELAS
    def tela_menu(s):
        s.txt("ORDEM DO FLUXO", 54, (230, 190, 80), (640, 100), True, True)
        n = sum(s.deck.values())
        s.txt(f"Seu deck: {n}/{TAM_DECK} cartas", 20, (120, 220, 140) if n == TAM_DECK else (240, 170, 80), (640, 180), True)
        for i, t in enumerate(("JOGAR CONTRA A IA", "JOGAR PVP (SALA)", "CRIAR / EDITAR DECK", "SAIR")): s.botao(s.btn_menu(i), t, sz=22)
        if s.msg:
            for k, l in enumerate(s.quebra(s.f(18), s.msg, 760)): s.txt(l, 18, (240, 140, 120), (640, 600 + k * 24), True)

    def tela_pvp(s):
        R = lambda y: pygame.Rect(490, y, 300, 56)
        if s.fase == "pvp":
            s.txt("JOGO ONLINE (PVP)", 44, (230, 190, 80), (640, 120), True, True)
            s.txt("Um jogador cria a sala e passa o código; o outro entra com ele.", 20, (200, 200, 210), (640, 190), True)
            for y, t in ((250, "CRIAR SALA"), (330, "ENTRAR EM SALA"), (410, "VOLTAR")): s.botao(R(y), t, sz=22)
        elif s.fase == "host":
            s.txt("SALA CRIADA", 40, (230, 190, 80), (640, 100), True, True)
            s.txt("Passe este código ao outro jogador:", 22, (200, 200, 210), (640, 180), True)
            s.txt(s.codigo, 80, (120, 220, 140), (640, 260), True, True)
            s.txt(f"(ou IP direto: {s.ip}:{PORTA})", 18, (160, 160, 175), (640, 330), True)
            s.txt("Aguardando o oponente conectar" + "." * (pygame.time.get_ticks() // 400 % 4), 22, (230, 190, 80), (640, 400), True)
            for k, l in enumerate(s.quebra(s.f(16), "Mesma rede (Wi-Fi/LAN): o código basta. Pela internet: libere a porta 5555 (TCP) no roteador e passe seu IP público "
                                           "como IP:porta, ou use uma VPN como ZeroTier/Radmin/Hamachi e passe o IP dela.", 760)):
                s.txt(l, 16, (150, 150, 165), (640, 470 + k * 22), True)
            s.botao(R(600), "CANCELAR", sz=22)
        else:
            s.txt("ENTRAR EM UMA SALA", 40, (230, 190, 80), (640, 110), True, True)
            s.txt("Digite o código da sala (ou IP:porta) e pressione ENTER", 20, (200, 200, 210), (640, 200), True)
            box = pygame.Rect(440, 250, 400, 60); pygame.draw.rect(s.tela, (40, 36, 52), box, border_radius=8); pygame.draw.rect(s.tela, (150, 110, 30), box, 2, border_radius=8)
            s.txt(s.entrada + ("|" if pygame.time.get_ticks() // 500 % 2 else ""), 34, (255, 255, 255), box.center, True, True)
            s.botao(R(380), "ENTRAR", bool(s.entrada), 22); s.botao(R(450), "VOLTAR", sz=22)
        if s.msg and s.fase != "host":
            for k, l in enumerate(s.quebra(s.f(18), s.msg, 760)): s.txt(l, 18, (240, 140, 120), (640, 540 + k * 24), True)

    # --- editor de deck
    def r_col(s, i): return pygame.Rect(20 + (i % 9) * 98, 80 + (i // 9) * 136, 92, 128)

    def lista_deck(s):
        return sorted((i for i, n in s.deck.items() if n > 0), key=lambda i: (s.modelos[i].custo, i))

    def pode_add(s, i):
        return s.deck.get(i, 0) < lim_carta(i) and sum(s.deck.values()) < TAM_DECK and not (EH_HEROI[i] and n_herois(s.deck) >= MAX_HEROIS)

    def add_carta(s, i):
        if s.pode_add(i): s.deck[i] = s.deck.get(i, 0) + 1

    def rem_carta(s, i):
        if s.deck.get(i, 0) > 0:
            s.deck[i] -= 1
            if not s.deck[i]: del s.deck[i]

    def clique_deck(s, pos, botao):
        for n, i in enumerate(ORDEM):
            if s.r_col(n).collidepoint(pos): s.add_carta(i) if botao == 1 else s.rem_carta(i); return
        for k, i in enumerate(s.lista_deck()):
            if pygame.Rect(925, 112 + k * 24, 340, 22).collidepoint(pos): s.rem_carta(i); return
        if pygame.Rect(925, 650, 105, 42).collidepoint(pos): s.deck = {}
        elif pygame.Rect(1040, 650, 105, 42).collidepoint(pos): s.deck = deck_aleatorio()
        elif pygame.Rect(1155, 650, 105, 42).collidepoint(pos): salvar_deck(s.deck); s.fase = "menu"

    def tela_deck(s):
        n = sum(s.deck.values()); mx, my = pygame.mouse.get_pos(); hov = None
        s.txt("CRIAR DECK", 34, (230, 190, 80), (20, 18), b=True)
        s.txt(f"Clique esquerdo: adicionar  |  direito (ou clique na lista): remover  |  heróis: até {LIM_HEROI} cópias (máx. {MAX_HEROIS} no total), lacaios: até {LIM_LACAIO}", 15, (170, 170, 185), (230, 30))
        for k, i in enumerate(ORDEM):
            r = s.r_col(k); c = s.deck.get(i, 0); cheio = not s.pode_add(i)
            s.carta(s.modelos[i], r, (90, 230, 120) if c else None)
            if cheio and not c:
                ov = pygame.Surface(r.size, pygame.SRCALPHA); ov.fill((0, 0, 0, 120)); s.tela.blit(ov, r.topleft)
            if c:
                pygame.draw.circle(s.tela, (20, 120, 50), (r.right - 14, r.y + 14), 13); s.txt(f"x{c}", 14, (255, 255, 255), (r.right - 14, r.y + 14), True, True)
            if r.collidepoint(mx, my): hov = i
        pygame.draw.rect(s.tela, (26, 22, 36), (915, 50, 355, 590), border_radius=8)
        s.txt(f"SEU DECK  {n}/{TAM_DECK}", 24, (120, 220, 140) if n == TAM_DECK else (240, 170, 80), (925, 58), b=True)
        for k, i in enumerate(s.lista_deck()):
            m = s.modelos[i]; r = pygame.Rect(925, 112 + k * 24, 340, 22)
            if r.collidepoint(mx, my): hov = i; pygame.draw.rect(s.tela, (60, 50, 80), r, border_radius=4)
            s.txt(f"{s.deck[i]}x  {m.nome}", 16, (230, 200, 90) if m.heroi else (225, 225, 235), (932, 114 + k * 24))
            s.txt(f"{m.custo}  {m.atk}/{m.hp}", 16, (150, 200, 255), (1210, 114 + k * 24))
        for x, t in ((925, "LIMPAR"), (1040, "ALEATÓRIO"), (1155, "VOLTAR")): s.botao(pygame.Rect(x, 650, 105, 42), t, sz=15)
        s.txt(f"Heróis: {n_herois(s.deck)}/{MAX_HEROIS}", 15, (230, 200, 90), (925, 620))
        if n != TAM_DECK: s.txt(f"Faltam {TAM_DECK - n} cartas para poder jogar.", 15, (240, 170, 80), (925, 700))
        if hov:
            m = s.modelos[hov]; s.txt(f"{m.nome} - {m.classe}   (custo {m.custo}, {m.atk}/{m.hp})   no deck: {s.deck.get(hov, 0)}/{lim_carta(hov)}", 22, (230, 190, 80), (20, 515), b=True)
            ls = s.quebra(s.f(18), m.desc, 860) + [f"{k}: {KWD[k]}" for k in sorted(m.kw)]
            for q, l in enumerate(ls[:6]): s.txt(l, 18, (220, 220, 230), (20, 550 + q * 24))

    # --- jogo
    def aviso(s):
        eu = s.eu
        if PEND:
            h = PEND[0]
            if h["j"] is not eu: return "Aguardando o oponente decidir..."
            if h["t"] == "invoc": return f"Mesa cheia! Clique em um lacaio seu para SUBSTITUÍ-LO por {h['u'].nome}, ou em DESCARTAR NOVO para matá-lo."
            return f"Mão cheia (máx. {MAX_MAO})! Clique em uma carta da mão para descartá-la."
        att = s.J[s.vez]
        if s.sub == "main": return ("Sua vez." + (" Você já fez o combate deste turno." if s.combatido else "")) if att is eu else "Vez do oponente..."
        if s.sub == "forcar": return ("REI DO ROCK! Clique em um inimigo enfraquecido (roxo) para obrigá-lo a bloquear Jesthar, ou em NÃO ESCOLHER." if att is eu else "O oponente está escolhendo quem vai bloquear Jesthar...")
        if s.sub == "bloq": return "Ataque inimigo! Clique no seu lacaio e depois no atacante para bloquear." if att.oponente is eu else "O oponente está escolhendo os bloqueios..."
        return ""

    def borda(s, u, w):
        eu = s.eu; att = s.J[s.vez]
        if PEND:
            h = PEND[0]
            if h["j"] is eu and ((w == "eu" and h["t"] == "invoc") or (w == "mao" and h["t"] == "desc")): return (230, 80, 80)
            return None
        if s.sub == "main" and att is eu:
            if w == "eu" and u in s.sel: return (255, 140, 40)
            if w == "eu" and u.pode_atacar and not s.combatido: return (90, 200, 110)
            if w == "mao" and not erro_carta(eu, u): return (90, 230, 120)
        elif s.sub == "forcar" and att is eu:
            if w == "op" and u.rock: return (190, 110, 255)
            if w == "eu" and u in s.atacantes: return (255, 140, 40)
        elif s.sub == "bloq":
            if w == "eu" and u is s.bsel: return (80, 160, 255)
            if w == "op" and u in s.atacantes: return (255, 140, 40)
        return None

    def desenhar_jogo(s):
        T = s.tela; e, p = s.op, s.eu
        pygame.draw.rect(T, (26, 22, 36), (1010, 0, 270, 760)); pygame.draw.line(T, (60, 50, 80), (20, 240), (990, 240), 2)
        s.txt(f"{e.nome}   FLUXO {e.nexus}   Mão {len(e.mao)}   Deck {len(e.deck)}   Cemitério {len(e.cemit)}", 20, (230, 120, 120), (20, 12), b=True)
        s.txt(f"{p.nome}   FLUXO {p.nexus}   Mana {p.mana}/{min(MAX_MANA, p.turnos)}   Deck {len(p.deck)}   Cemitério {len(p.cemit)}", 20, (120, 200, 255), (20, 555), b=True)
        for u, r, w in s.alvos(): s.carta(u, r, s.borda(u, w))
        for a, b in s.bl_tmp.items():
            if a in e.mesa and b in p.mesa:
                pygame.draw.line(T, (80, 160, 255), s.r_mesa(e, e.mesa.index(a)).midbottom, s.r_mesa(p, p.mesa.index(b)).midtop, 4)
        if PEND and PEND[0]["t"] == "invoc": s.carta(PEND[0]["u"], pygame.Rect(30, 425, 84, 120), (230, 80, 80))
        for k, l in enumerate(s.quebra(s.f(18), s.aviso(), 800)[:2]): s.txt(l, 18, (255, 200, 120), (560, 478 + k * 24), True)
        if s.res or s.sub == "rev": s.arena_desenhar()
        mx, my = pygame.mouse.get_pos()
        lista = [(u, r) for u, r, i in s.arena()] if (s.res or s.sub == "rev") else [(u, r) for u, r, w in s.alvos()]
        hov = next((u for u, r in lista if r.collidepoint(mx, my)), None)
        if hov:
            s.carta(hov, pygame.Rect(1025, 10, 230, 322)); y = 338
            st = [hov.status()] if hov.status() else []
            for l in (s.quebra(s.f(14), hov.desc, 240) + st + [f"{k}: {KWD[k]}" for k in sorted(hov.kw)])[:7]:
                s.txt(l, 14, (220, 220, 230), (1022, y)); y += 18
        for i, l in enumerate([w for l in LOG for w in s.quebra(s.f(13), l, 245)][-8:]):
            s.txt(l, 13, (190, 190, 205), (1022, 470 + i * 21))
        att = s.J[s.vez]
        if s.perdedor is None:
            if s.res: s.botao(s.B1, "CONTINUAR")
            elif PEND:
                if PEND[0]["j"] is p and PEND[0]["t"] == "invoc": s.botao(s.B1, "DESCARTAR NOVO")
            elif s.sub == "main" and att is p:
                s.botao(s.B1, "COMBATE USADO" if s.combatido else f"ATACAR ({len(s.sel)})", bool(s.sel) and not s.combatido); s.botao(s.B2, "FIM DE TURNO")
            elif s.sub == "forcar" and att is p: s.botao(s.B1, "NÃO ESCOLHER")
            elif s.sub == "bloq" and att.oponente is p: s.botao(s.B1, "CONFIRMAR BLOQUEIOS"); s.botao(s.B2, "LIMPAR BLOQUEIOS")
            elif s.sub == "rev" and s.decisor() is p: s.botao(s.B1, "CONFIRMAR COMBATE"); s.botao(s.B2, "REFAZER", s.pode_refazer())
        else:
            v = s.perdedor is not p; ov = pygame.Surface((1280, 760), pygame.SRCALPHA); ov.fill((0, 0, 0, 190)); T.blit(ov, (0, 0))
            s.txt("VITÓRIA!" if v else "DERROTA...", 80, (230, 190, 80) if v else (200, 70, 70), (640, 340), True, True)
            if s.motivo: s.txt(s.motivo, 22, (220, 220, 230), (640, 400), True)
            s.txt("Clique para voltar ao menu", 22, (220, 220, 230), (640, 440), True)

    def desenhar(s):
        s.tela.fill((18, 16, 26)); f = s.fase
        if f == "menu": s.tela_menu()
        elif f == "deck": s.tela_deck()
        elif f in ("pvp", "host", "join"): s.tela_pvp()
        else: s.desenhar_jogo()
        s.desenhar_vol()

    def tecla(s, ev):
        if s.fase != "join":
            if ev.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS): s.set_vol(s.vol + .05)
            elif ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS): s.set_vol(s.vol - .05)
            return
        if ev.key == pygame.K_RETURN: s.tentar_entrar()
        elif ev.key == pygame.K_BACKSPACE: s.entrada = s.entrada[:-1]
        elif ev.unicode and ev.unicode.isprintable() and len(s.entrada) < 30: s.entrada += ev.unicode.upper() if "." not in s.entrada else ev.unicode

    def run(s):
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: salvar_deck(s.deck); s.fechar_rede(); return
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3): s.clique(ev.pos, ev.button)
                if ev.type == pygame.MOUSEMOTION and s.arrasta: s.set_vol((ev.pos[0] - s.r_vol().x) / s.r_vol().w)
                if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1: s.arrasta = False
                if ev.type == pygame.KEYDOWN: s.tecla(ev)
            s.rede_poll(); s.desenhar(); pygame.display.flip(); s.rel.tick(30)


def lista_imagens():
    nomes = [(H.img, H.nome) for H in HEROIS] + [(slug(m[0]), m[0]) for m in LACAIOS] + [("esqueleto", "Esqueleto / Esqueleto Ferrenho (ficha)")]
    return "\n".join(f"assets/{k}.png   <- {n}" for k, n in nomes) + "\nassets/musica.ogg (ou .mp3/.wav)   <- música de fundo"


if __name__ == "__main__":
    if "--imagens" in sys.argv: print(lista_imagens())
    else: App().run()
