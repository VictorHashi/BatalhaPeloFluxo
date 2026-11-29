"""Motor de combate, resolução de dano, turnos, pendências e classe Jogador."""

import constantes
from cartas_base import Feitico, Lacaio
from constantes import (
    DANO_SEM_CARTAS,
    FX_EVENTOS,
    MAX_MANA,
    MAX_MAO,
    MAX_MESA,
    NEXUS,
    RNG,
    Controle,
    Palavra,
    Pendencia,
    checar,
    curar,
    log,
    valor,
)


def _snap_combate(J, extra=()):
    su = {}
    for p in J:
        for u in p.mesa:
            su[id(u)] = {"atk": u.atk, "hp": u.hp, "maxhp": u.maxhp, "kw": set(u.kw), "vivo": True}
    for u in extra:
        if id(u) not in su:
            su[id(u)] = {
                "atk": u.atk,
                "hp": u.hp,
                "maxhp": u.maxhp,
                "kw": set(u.kw),
                "vivo": u in u.dono.mesa,
            }
    return su, {id(p): p.nexus for p in J}


def _reg_passo(modo, att, alvo, obs, dano, esmagar=0, cura=0):
    if constantes.COMBATE_OBS is None:
        return
    fx = list(FX_EVENTOS)
    FX_EVENTOS.clear()
    su, sn = _snap_combate(
        constantes.COMBATE_OBS["J"],
        [att] + ([alvo] if alvo else []) + obs["mortos"] + [x[0] for x in obs["nuvens"]],
    )
    constantes.COMBATE_OBS["passos"].append(
        {
            "modo": modo,
            "att": att,
            "alvo": alvo,
            "dano": dano,
            "dano_real": obs["dano_real"],
            "bar": obs["bar"],
            "nuvens": list(obs["nuvens"]),
            "esmagar": esmagar,
            "cura": cura + obs["cura"],
            "mortos": list(obs["mortos"]),
            "fx": fx,
            "su": su,
            "sn": sn,
        }
    )


def ferir(alvo, n, fonte=None, _obs=None):
    if n <= 0 or alvo not in alvo.dono.mesa:
        return
    n = alvo.redirecionar_dano(n, fonte, _obs)
    if n <= 0 or alvo not in alvo.dono.mesa:
        return
    if Palavra.BARREIRA in alvo.kw:
        alvo.kw.discard(Palavra.BARREIRA)
        log(f"A barreira de {alvo.nome} absorveu o dano!")
        if _obs is not None:
            _obs["bar"] = True
        return
    if fonte and Palavra.ROUBO_DE_VIDA in fonte.kw:
        curar(fonte.dono, n)
        if _obs is not None:
            _obs["cura"] += n
    alvo.hp -= n
    alvo.dano_sofrido += n
    if _obs is not None:
        _obs["dano_real"] += n
    if alvo.hp > 0:
        alvo.ao_sofrer()
        return
    if alvo.ao_cair():
        return
    d = alvo.dono
    d.mesa.remove(alvo)
    log(f"{alvo.nome} caiu!")
    d.enterrar(alvo)
    if _obs is not None:
        _obs["mortos"].append(alvo)
    if fonte:
        fonte.kills += 1
        if fonte.hp > 0 and fonte in fonte.dono.mesa:
            fonte.ao_matar()
    alvo.ao_morrer()


Lacaio._ferir_fn = staticmethod(ferir)


def atacar(a, alvo):
    for i in range(a.golpes):
        if a not in a.dono.mesa:
            break
        o = a.inimigo
        if alvo is None:
            d = a.atk + a.bonus(None)
            o.nexus -= d
            cura = d if Palavra.ROUBO_DE_VIDA in a.kw else 0
            if cura:
                curar(a.dono, cura)
            log(f"{a.nome} acerta o Fluxo por {d}! ({o.nexus})")
            a.ao_golpear()
            _reg_passo(
                "golpe",
                a,
                None,
                {"dano_real": d, "bar": False, "nuvens": [], "cura": 0, "mortos": []},
                d,
                cura=cura,
            )
            checar(o)
        else:
            if alvo not in o.mesa:
                break
            d = a.atk + a.bonus(alvo)
            hp0 = alvo.hp + alvo.escudo_extra()
            bar = Palavra.BARREIRA in alvo.kw
            # Ataque duplo: o 1º golpe é rápido (sem contra-ataque); no 2º o contra-ataque é simultâneo.
            duplo = a.golpes == 2
            contra = 0 if duplo and i == 0 else alvo.atk
            log(f"{a.nome} golpeia {alvo.nome} ({d})")
            obs = {"dano_real": 0, "bar": False, "nuvens": [], "cura": 0, "mortos": []}
            esm = 0
            try:
                ferir(alvo, d, a, obs)
                if Palavra.ESMAGAR in a.kw and not bar and d > hp0:
                    esm = d - hp0
                    o.nexus -= esm
                    log(f"{Palavra.ESMAGAR}! {esm} no Fluxo.")
                a.ao_golpear()
            finally:
                _reg_passo("golpe", a, alvo, obs, d, esmagar=esm)
            if esm:
                checar(o)
            if contra and (duplo or alvo in o.mesa or Palavra.ATAQUE_RAPIDO not in a.kw):
                obs_c = {"dano_real": 0, "bar": False, "nuvens": [], "cura": 0, "mortos": []}
                try:
                    ferir(a, contra, alvo, obs_c)
                finally:
                    _reg_passo("contra", alvo, a, obs_c, contra)


def pode_bloquear(b, a):
    return not b.assustado and (Palavra.ESQUIVO not in a.kw or Palavra.ESQUIVO in b.kw)


def bloqueios_ia(d, atacantes, forcados=None):
    res = dict(forcados or {})
    usados = set(res.values())
    livres = [u for u in d.mesa if u not in usados]
    total = sum(x.atk * x.golpes for x in atacantes if x not in res)
    for a in sorted([x for x in atacantes if x not in res], key=lambda x: -x.atk * x.golpes):
        L = [u for u in livres if pode_bloquear(u, a)]
        if not L:
            continue
        dano = a.atk * a.golpes
        ideal = [u for u in L if u.hp > dano and u.atk >= a.hp]
        troca = [u for u in L if u.atk >= a.hp and u.custo <= a.custo]
        if ideal:
            b = ideal[0]
        elif d.nexus <= total + 3:
            b = max(L, key=lambda u: u.hp)
        elif troca:
            b = troca[0]
        else:
            continue
        res[a] = b
        livres.remove(b)
    return res


def resolver(j, atacantes, bl):
    """Resolve o combate estritamente na ordem da esquerda para a direita."""
    o = j.oponente
    for a in atacantes:
        a.pode_atacar = False
        if a not in j.mesa:
            continue
        b = bl.get(a)
        atacar(a, b if b in o.mesa else None)


def notificar_aliado_entrou(j, u):
    for aliado in list(j.mesa):
        aliado.ao_aliado_entrar(u)


def sacrificar(alvo, atq_lista=None):
    d = alvo.dono
    if not d or alvo not in d.mesa:
        return False
    d.mesa.remove(alvo)
    if atq_lista is not None and alvo in atq_lista:
        atq_lista.remove(alvo)
    log(f"{alvo.nome} foi sacrificado!")
    d.enterrar(alvo)
    alvo.ao_morrer()
    avancar_pend()
    return True


class Jogador:
    def __init__(self, nome, ctrl, deck_ids, fab):
        self.nome, self.ctrl, self.nexus = nome, ctrl, NEXUS
        self.deck = [fab[i]() for i in deck_ids]
        RNG.shuffle(self.deck)
        self.mao, self.mesa, self.cemit, self.mana, self.turnos, self.oponente = [], [], [], 0, 0, None
        self.atacou_turno = False

    def enterrar(self, u):
        """Manda uma carta ao cemitério (invocações/fichas simplesmente deixam de existir)."""
        if not u.token and not u.invocacao:
            self.cemit.append(u.copia())

    def comprar(self):
        if not self.deck and self.cemit:
            self.deck, self.cemit = self.cemit, []
            RNG.shuffle(self.deck)
            log(f"{self.nome}: o cemitério foi embaralhado de volta ao deck ({len(self.deck)} cartas).")
        if not self.deck:
            self.nexus -= DANO_SEM_CARTAS
            log(f"{self.nome}: sem cartas, -{DANO_SEM_CARTAS} de Fluxo!")
            checar(self)
            return
        self.mao.append(self.deck.pop())
        if len(self.mao) > MAX_MAO:
            constantes.PEND.append({"t": Pendencia.DESCARTE, "j": self})
            log(f"{self.nome}: mão acima de {MAX_MAO}, é preciso descartar!")
            avancar_pend()

    def jogar(self, c):
        self.mana -= c.custo
        self.mao.remove(c)
        if isinstance(c, Feitico) or c.eh_feitico(self):
            f = c if isinstance(c, Feitico) else c.como_feitico()
            log(f"{self.nome} conjura o feitiço {f.nome}!")
            f.executar(self)
            self.enterrar(c)
        else:
            log(f"{self.nome} joga {c.nome}")
            self.invocar(c)

    def invocar(self, u):
        """Coloca u na mesa; com a mesa cheia, o dono escolhe: substituir uma unidade ou matar a nova."""
        u.dono = self
        if len(self.mesa) < MAX_MESA:
            self.entrar(u)
        else:
            constantes.PEND.append({"t": Pendencia.INVOCACAO, "j": self, "u": u})
            log(f"Mesa cheia! {self.nome} decide o destino de {u.nome}.")
            avancar_pend()

    def entrar(self, u):
        self.mesa.append(u)
        u.ao_entrar()
        notificar_aliado_entrou(self, u)
        avancar_pend()


def _entrar_ao_lado(j, u, atq_ref, atq_lista):
    """Coloca 'u' à esquerda de 'atq_ref' (na mesa e entre os atacantes), se houver referência."""
    if atq_ref is None or atq_ref not in j.mesa:
        j.entrar(u)
        return
    j.mesa.insert(j.mesa.index(atq_ref), u)
    if atq_lista is not None and atq_ref in atq_lista:
        atq_lista.insert(atq_lista.index(atq_ref), u)
    u.ao_entrar()
    notificar_aliado_entrou(j, u)


def resolver_pend(esc):
    h = constantes.PEND.pop(0)
    j = h["j"]
    if h["t"] == Pendencia.INVOCACAO:
        u = h["u"]
        atq_ref, atq_lista = h.get("atq_ref"), h.get("atq_lista")
        if 0 <= esc < len(j.mesa):
            v = j.mesa[esc]
            log(f"{u.nome} substitui {v.nome}!")
            j.enterrar(v)
            if atq_lista is not None and atq_ref is not None:
                pos_atq = atq_lista.index(v) if v in atq_lista else None
                if v in atq_lista:
                    atq_lista.remove(v)
                if v is atq_ref:
                    j.mesa[esc] = u
                    if pos_atq is not None:
                        atq_lista.insert(pos_atq, u)
                else:
                    j.mesa.pop(esc)
                    idx_m = j.mesa.index(atq_ref) if atq_ref in j.mesa else len(j.mesa)
                    j.mesa.insert(idx_m, u)
                    if atq_ref in atq_lista:
                        atq_lista.insert(atq_lista.index(atq_ref), u)
            else:
                j.mesa[esc] = u
            u.ao_entrar()
            notificar_aliado_entrou(j, u)
        elif len(j.mesa) < MAX_MESA:
            _entrar_ao_lado(j, u, atq_ref, atq_lista)
        else:
            log(f"{u.nome} foi morto.")
            j.enterrar(u)
    elif h["t"] == Pendencia.SACRIFICIO:
        src = h["src"]
        atq_lista = h.get("atq_lista")
        if 0 <= esc < len(j.mesa):
            v = j.mesa[esc]
            if v is not src and sacrificar(v, atq_lista):
                reerg = h["criar_invocacao"](v)
                log(f"{src.nome} reergue {reerg.nome}!")
                j.invocar(reerg)
        else:
            log(f"{src.nome} optou por não sacrificar nenhum aliado.")
    elif j.mao:
        c = j.mao.pop(min(max(esc, 0), len(j.mao) - 1))
        log(f"{j.nome} descarta {c.nome}.")
        j.enterrar(c)


def _valor_sacrificio_ia(u):
    """Para a IA escolher quem sacrificar: prefere cartas com ao_morrer/ao_entrar ou menor risco."""
    bonus = 0
    dados = getattr(u, "dados", None)
    if dados and dados.ao_cair:
        bonus += 6
    if dados and dados.ao_entrar:
        bonus += 4
    if getattr(u, "heroi", False):
        bonus -= 4
    return bonus - (u.atk + u.hp) * 0.2


def avancar_pend():
    """Resolve pendências que não dependem de ninguém (sobrou espaço / IA decide sozinha)."""
    while constantes.PEND:
        h = constantes.PEND[0]
        j = h["j"]
        if h["t"] == Pendencia.INVOCACAO and len(j.mesa) < MAX_MESA:
            constantes.PEND.pop(0)
            _entrar_ao_lado(j, h["u"], h.get("atq_ref"), h.get("atq_lista"))
        elif h["t"] == Pendencia.DESCARTE and len(j.mao) <= MAX_MAO:
            constantes.PEND.pop(0)
        elif h["t"] == Pendencia.SACRIFICIO and not any(u is not h["src"] for u in j.mesa):
            constantes.PEND.pop(0)
        elif j.ctrl == Controle.IA:
            if h["t"] == Pendencia.INVOCACAO:
                cand = [x for x in j.mesa if x is not h.get("atq_ref")] or j.mesa
                w = min(cand, key=valor)
                resolver_pend(j.mesa.index(w) if valor(h["u"]) > valor(w) else -1)
            elif h["t"] == Pendencia.SACRIFICIO:
                cand = [x for x in j.mesa if x is not h["src"]]
                melhor = max(cand, key=_valor_sacrificio_ia)
                resolver_pend(j.mesa.index(melhor))
            else:
                resolver_pend(j.mao.index(min(j.mao, key=valor)))
        else:
            break


def inicio_turno(j):
    j.turnos += 1
    j.mana = min(MAX_MANA, j.turnos)
    j.atacou_turno = False
    for u in j.mesa:
        u.assustado = False
        u.pode_atacar = True
        u.atacou = False
        u.rock_turno = False
    j.comprar()
    for u in list(j.mesa):
        u.inicio_turno()


def erro_carta(j, c):
    if c.custo > j.mana:
        return "Mana insuficiente!"
