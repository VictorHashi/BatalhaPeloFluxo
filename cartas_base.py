"""Classes base de cartas (Unidade, Invocacao, Feitico, Lacaio) e sistema de efeitos."""

from typing import NamedTuple, Optional

from constantes import (
    CARTAS_FEITICO,
    RNG,
    Tipo,
    TipoEfeito,
    checar,
    emitir_fx,
    log,
    slug,
)


class Feitico:
    """Carta de feitiço (efeito imediato, sem ocupar espaço na mesa)."""

    tipo = Tipo.FEITICO
    classe = Tipo.FEITICO
    heroi = False
    invocacao = False
    token = False
    kw = ()
    atk = hp = maxhp = 0
    assustado = False
    pode_atacar = False

    def __init__(self, nome, custo, desc, img, cor, ao_conjurar, origem=None):
        self.nome, self.custo, self.desc, self.img, self.cor, self.ao_conjurar, self.origem = (
            nome,
            custo,
            desc,
            img,
            cor,
            ao_conjurar,
            origem,
        )

    def copia(self):
        return Feitico(self.nome, self.custo, self.desc, self.img, self.cor, self.ao_conjurar, self.origem)

    def status(self):
        return f"{self.tipo} de {self.origem}" if self.origem else self.tipo

    def eh_feitico(self, j=None):
        return True

    def executar(self, j):
        self.ao_conjurar(j)


class DadosFeitico(NamedTuple):
    """Definição declarativa para adicionar novos feitiços avulsos facilmente."""

    nome: str
    custo: int
    desc: str
    cor: tuple
    ao_conjurar: object
    img: str = ""

    def criar(self):
        return Feitico(self.nome, self.custo, self.desc, self.img or slug(self.nome), self.cor, self.ao_conjurar)


class Unidade:
    """Classe base para Heróis, Lacaios e Invocações."""

    nome = desc = img = ""
    classe = Tipo.LACAIO
    tipo = Tipo.LACAIO
    custo = atk = hp = 0
    golpes = 1
    heroi = False
    token = False
    invocacao = False
    cor = (80, 80, 100)
    kw0 = ()
    feitico_nome = ""
    feitico_desc = f"FEITIÇO: Compre {CARTAS_FEITICO} cartas."

    def __init__(self):
        self.maxhp = self.hp
        self.dono = None
        self.kills = 0
        self.nivel = 1
        self.kw = set(self.kw0)
        self.assustado = False
        self.pode_atacar = False
        self.atacou = False
        self.rock_turno = False
        self.dano_sofrido = 0
        if self.heroi:
            self.tipo = Tipo.HEROI

    @property
    def inimigo(self):
        return self.dono.oponente

    def copia(self):
        return type(self)()  # cópia "nova" (sem buffs) para o cemitério

    def eh_feitico(self, j=None):
        d = j or self.dono
        return bool(self.heroi and d and any(type(u) is type(self) for u in d.mesa))

    def ao_feitico(self, j):
        for _ in range(CARTAS_FEITICO):
            j.comprar()

    def como_feitico(self):
        fnome = self.feitico_nome or f"{Tipo.FEITICO} de {self.nome}"
        return Feitico(fnome, self.custo, self.feitico_desc, self.img, self.cor, self.ao_feitico, self.nome)

    def ao_entrar(self):
        pass

    def ao_aliado_entrar(self, aliado):
        pass

    def inicio_turno(self):
        pass

    def finalizar_turno(self):
        pass

    def ao_atacar(self, atacantes=None):
        self.atacou = True

    def ao_golpear(self):
        pass

    def ao_matar(self):
        pass

    def ao_sofrer(self):
        pass

    def ao_cair(self):
        return False  # True = sobreviveu (ex.: Inferno de Annam)

    def ao_morrer(self):
        pass  # depois de removido da mesa

    def redirecionar_dano(self, n, fonte=None, _obs=None):
        """Permite absorver ou redirecionar dano antes de aplicá-lo à unidade."""
        return n

    def escudo_extra(self):
        """Vida de escudos protetores somada ao cálculo de Esmagar."""
        return 0

    def pode_escolher_bloqueador(self):
        return False

    def bloqueadores_elegiveis(self, inimigo, usados):
        return []

    def bonus(self, alvo):
        return 0

    def status(self):
        return ""


class Invocacao(Unidade):
    """Unidade invocada em campo (não vai ao cemitério nem ao deck)."""

    tipo = Tipo.INVOCACAO
    classe = Tipo.INVOCACAO
    token = True
    invocacao = True


# Registro de invocação padrão usada pelo efeito INVOCA (preenchido por invocacoes.py)
_INVOCACAO_PADRAO = None


def registrar_invocacao_padrao(cls):
    global _INVOCACAO_PADRAO
    _INVOCACAO_PADRAO = cls


def criar_invocacao_padrao():
    return _INVOCACAO_PADRAO()


class Efeito(NamedTuple):
    """Efeito declarativo de lacaio, usado em 'ao_entrar' e 'ao_cair'."""

    tipo: str
    valor: int = 1

    def descricao(self):
        n = self.valor
        nome_inv = _INVOCACAO_PADRAO.nome if _INVOCACAO_PADRAO else "Invocação"
        atk_inv = _INVOCACAO_PADRAO.atk if _INVOCACAO_PADRAO else 1
        hp_inv = _INVOCACAO_PADRAO.hp if _INVOCACAO_PADRAO else 1
        invocados = f"um {nome_inv}" if n == 1 else f"{n} {nome_inv}s"
        textos = {
            TipoEfeito.CURA: f"cura até {n} de vida de um aliado ferido",
            TipoEfeito.TIRO: f"{n} de dano em um inimigo aleatório",
            TipoEfeito.AREA: f"{n} de dano a TODOS os inimigos",
            TipoEfeito.COMPRA: f"compra {n} {'carta' if n == 1 else 'cartas'}",
            TipoEfeito.BUFF: f"+{n}/+{n} em um aliado aleatório",
            TipoEfeito.GRITO: f"todos os aliados ganham +{n} de ataque",
            TipoEfeito.INVOCA: f"invoca {invocados} {atk_inv}/{hp_inv}",
            TipoEfeito.FLUXO: f"{n} de dano ao Fluxo inimigo",
        }
        return textos[self.tipo]


def aplicar_efeito(u, ef, ferir_fn):
    """Aplica o Efeito 'ef' da unidade 'u' (nada acontece se for None)."""
    if ef is None:
        return
    tipo, n = ef
    d, o = u.dono, u.inimigo
    if tipo == TipoEfeito.CURA:
        al = [x for x in d.mesa if x is not u and x.hp < x.maxhp]
        if al:
            x = RNG.choice(al)
            ganho = min(n, x.maxhp - x.hp)
            x.hp += ganho
            log(f"{u.nome} cura {ganho} de vida de {x.nome}!")
    elif tipo == TipoEfeito.TIRO:
        if o.mesa:
            alvo = RNG.choice(o.mesa)
            emitir_fx({"t": "dano_u", "src": u, "dst": alvo, "n": n})
            ferir_fn(alvo, n, u)
    elif tipo == TipoEfeito.AREA:
        log(f"{u.nome} atinge todos os inimigos!")
        for x in list(o.mesa):
            emitir_fx({"t": "dano_u", "src": u, "dst": x, "n": n})
            ferir_fn(x, n, u)
    elif tipo == TipoEfeito.COMPRA:
        log(f"{u.nome}: {d.nome} compra {n} {'carta' if n == 1 else 'cartas'}.")
        for _ in range(n):
            d.comprar()
    elif tipo == TipoEfeito.BUFF:
        al = [x for x in d.mesa if x is not u]
        if al:
            x = RNG.choice(al)
            x.atk += n
            x.hp += n
            x.maxhp += n
            log(f"{u.nome} inspira {x.nome}: +{n}/+{n}")
    elif tipo == TipoEfeito.GRITO:
        log(f"{u.nome} lidera o time: +{n} de ataque!")
        for x in d.mesa:
            if x is not u:
                x.atk += n
    elif tipo == TipoEfeito.INVOCA:
        for _ in range(n):
            d.invocar(criar_invocacao_padrao())
    elif tipo == TipoEfeito.FLUXO:
        emitir_fx({"t": "dano_n", "src": u, "alvo_j": o, "n": n})
        o.nexus -= n
        log(f"{u.nome} causa {n} de dano ao Fluxo de {o.nome}!")
        checar(o)


class DadosLacaio(NamedTuple):
    """Definição declarativa de um lacaio para facilitar novas cartas em lacaios.py."""

    nome: str
    custo: int
    atk: int
    hp: int
    cor: tuple
    kw: tuple = ()
    sabor: str = ""
    ao_entrar: Optional[Efeito] = None
    ao_cair: Optional[Efeito] = None

    @property
    def desc(self):
        partes = [self.sabor] if self.sabor else []
        if self.ao_entrar:
            partes.append(f"Ao entrar: {self.ao_entrar.descricao()}.")
        if self.ao_cair:
            partes.append(f"Ao cair: {self.ao_cair.descricao()}.")
        return " ".join(partes)


class Lacaio(Unidade):
    """Instância jogável criada a partir de um DadosLacaio."""

    _ferir_fn = None

    def __init__(self, dados):
        self.dados = dados
        self.nome, self.custo, self.atk, self.hp, self.cor = (
            dados.nome,
            dados.custo,
            dados.atk,
            dados.hp,
            dados.cor,
        )
        self.kw0, self.desc = dados.kw, dados.desc
        self.img = slug(self.nome)
        super().__init__()

    def copia(self):
        return Lacaio(self.dados)

    def ao_entrar(self):
        aplicar_efeito(self, self.dados.ao_entrar, self._ferir_fn)

    def ao_morrer(self):
        aplicar_efeito(self, self.dados.ao_cair, self._ferir_fn)
