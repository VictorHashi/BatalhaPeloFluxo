import inspect

from cartas_base import Invocacao, registrar_invocacao_padrao
from constantes import slug
"""Invocações do jogo (fichas que não vão ao cemitério nem ao deck).

Para adicionar uma nova invocação:
1. Crie uma subclasse de `Invocacao` definindo `nome`, `atk`, `hp`, `cor`, `desc` e `img = slug(nome)`.
2. Adicione a classe na lista `INVOCACOES` no final deste arquivo.
"""

from cartas_base import Invocacao, registrar_invocacao_padrao
from constantes import slug


class Esqueleto(Invocacao):
    nome = "Esqueleto"
    classe = "Morto-vivo"
    atk = 1
    hp = 1
    cor = (150, 150, 140)
    desc = "Invocação morta-viva (não vai ao cemitério ou deck)."
    img = "esqueleto"


class NuvemFofa(Invocacao):
    nome = "Nuvem Fofa"
    custo = 0
    atk = 5
    hp = 2
    img = slug(nome)
    cor = (200, 220, 245)
    desc = "Invocação de Michele. Absorve o dano no lugar de Michele."


class Reerguido(Invocacao):
    def __init__(self, origem):
        self._origem_cls = getattr(origem, "_origem_cls", type(origem))
        self.nome = f"{origem.nome} reerguido"
        self.classe = origem.classe
        self.custo = origem.custo
        self.atk = origem.atk
        self.hp = max(1, origem.hp)
        self.kw0 = tuple(origem.kw)
        self.golpes = origem.golpes
        self.desc = origem.desc
        self.img = origem.img
        self.cor = origem.cor
        for attr in ("dados", "golpes_dados"):
            if hasattr(origem, attr):
                setattr(self, attr, getattr(origem, attr))
        super().__init__()
        self.maxhp = max(origem.maxhp, self.hp)
        self.nivel = origem.nivel
        self.kills = origem.kills
        self.dano_sofrido = origem.dano_sofrido

    def __getattr__(self, nome):
        if nome == "_origem_cls":
            raise AttributeError(nome)
        cls_ori = object.__getattribute__(self, "_origem_cls")
        raw = inspect.getattr_static(cls_ori, nome)
        if isinstance(raw, staticmethod):
            return raw.__func__
        if isinstance(raw, classmethod):
            return raw.__func__.__get__(cls_ori, type(cls_ori))
        val = getattr(cls_ori, nome)
        if callable(val):
            return val.__get__(self, cls_ori)
        return val

    def _delegar(self, metodo, *args):
        fn = getattr(self._origem_cls, metodo, None)
        if fn:
            return fn(self, *args)

    def ao_entrar(self):
        return self._delegar("ao_entrar")

    def ao_aliado_entrar(self, aliado):
        return self._delegar("ao_aliado_entrar", aliado)

    def inicio_turno(self):
        return self._delegar("inicio_turno")

    def finalizar_turno(self):
        return self._delegar("finalizar_turno")

    def ao_atacar(self, atacantes=None):
        return self._delegar("ao_atacar", atacantes)

    def ao_golpear(self):
        return self._delegar("ao_golpear")

    def ao_matar(self):
        return self._delegar("ao_matar")

    def ao_sofrer(self):
        return self._delegar("ao_sofrer")

    def ao_cair(self):
        return bool(self._delegar("ao_cair"))

    def ao_morrer(self):
        return self._delegar("ao_morrer")

    def redirecionar_dano(self, n, fonte=None, _obs=None):
        res = self._delegar("redirecionar_dano", n, fonte, _obs)
        return n if res is None else res

    def escudo_extra(self):
        res = self._delegar("escudo_extra")
        return 0 if res is None else res

    def pode_escolher_bloqueador(self):
        return bool(self._delegar("pode_escolher_bloqueador"))

    def bloqueadores_elegiveis(self, inimigo, usados):
        res = self._delegar("bloqueadores_elegiveis", inimigo, usados)
        return [] if res is None else res

    def bonus(self, alvo):
        res = self._delegar("bonus", alvo)
        return 0 if res is None else res

    def status(self):
        res = self._delegar("status")
        return res or "Invocação reerguida"


registrar_invocacao_padrao(Esqueleto)

INVOCACOES = [Esqueleto, NuvemFofa]
