"""Heróis do jogo e seus feitiços exclusivos quando já estão em campo.

Para adicionar um novo herói:
1. Crie uma subclasse de `Unidade` com `heroi = True`, `nome`, `classe`, `custo`, `atk`, `hp`, `img`,
   `feitico_nome` e `desc` (e sobrescreva os gatilhos desejados: `ao_entrar`, `ao_atacar`, `ao_matar`, etc.).
2. Opcionalmente sobrescreva `ao_feitico(self, j)` e `feitico_desc` para definir um feitiço próprio.
3. Adicione a classe na lista `HEROIS` no final deste arquivo.
"""

from cartas_base import Unidade
from combate import avancar_pend, ferir, pode_bloquear
from constantes import MAX_MESA, PEND, RNG, Palavra, Pendencia, emitir_fx, log
from feiticos import comprar_duas
from invocacoes import Esqueleto, NuvemFofa, Reerguido


class Loch(Unidade):
    nome = "Akkor Loch"
    classe = "Bárbaro"
    custo = 5
    atk = 5
    hp = 5
    img = "loch"
    heroi = True
    feitico_nome = "Fervor de Annam"
    RENASCIMENTO = "Inferno de Annam"
    DANO_FERVER, CURA_FERVER, VIDA_RENASCIDO = 1, 1, 2
    desc = (
        f"FERVER: ao atacar (antes dos bloqueios), causa {DANO_FERVER} de dano a TODOS os inimigos; "
        f"no nível 2, cura {CURA_FERVER}. {RENASCIMENTO} (NÍVEL 2): ao morrer no nível 1, "
        f"renasce com {VIDA_RENASCIDO} de vida, ganha {Palavra.ESMAGAR} e ativa FERVER."
    )

    def status(self):
        return (
            f"Nível 2 ({self.RENASCIMENTO} ativo)"
            if self.nivel == 2
            else f"Nível 1 ({self.RENASCIMENTO} disponível)"
        )

    def ao_feitico(self, j):
        comprar_duas(j)

    def ferver(self):
        log(f"{self.nome} incendeia o campo!")
        for u in list(self.inimigo.mesa):
            emitir_fx({"t": "dano_u", "src": self, "dst": u, "n": self.DANO_FERVER})
            ferir(u, self.DANO_FERVER, self)

    def ao_atacar(self, atacantes=None):
        self.atacou = True
        self.ferver()
        if self.nivel == 2:
            self.hp = min(self.maxhp, self.hp + self.CURA_FERVER)
            log(f"{self.nome} se cura com o calor da batalha!")

    def ao_morrer(self):
        if self.nivel != 1 or not self.dono:
            return
        self.nivel = 2
        self.hp = self.maxhp = self.VIDA_RENASCIDO
        self.kw.add(Palavra.ESMAGAR)
        self.pode_atacar = False
        self.atacou = False
        log(f"{self.nome} subiu para o Nível 2 e renasce das cinzas com {self.VIDA_RENASCIDO} de vida e {Palavra.ESMAGAR}!")
        self.dono.invocar(self)
        self.ferver()


class Jesthar(Unidade):
    nome = "Jesthar"
    classe = "Bardo"
    custo = 3
    atk = 2
    hp = 3
    img = "jesthar"
    heroi = True
    feitico_nome = "Acorde do Caos"
    TITULO = "Rei do Rock"
    REDUCAO_ATK, ALVOS_ATAQUE, PODER_PARA_EVOLUIR = 1, 2, 1
    desc = (
        f"Ao entrar: -{REDUCAO_ATK}/-0 em todos os inimigos. Ao atacar: -{REDUCAO_ATK}/-0 em {ALVOS_ATAQUE} "
        f"inimigos aleatórios. NÍVEL 2 ({TITULO}): ao reduzir o poder de um inimigo abaixo de {PODER_PARA_EVOLUIR}, "
        "pode escolher quem o bloqueia entre inimigos debilitados neste turno."
    )

    def status(self):
        if self.nivel == 2:
            return f"Nível 2: O {self.TITULO} (escolhe bloqueador debilitado)"
        return f"Nível 1 (sobe ao reduzir poder inimigo para menos de {self.PODER_PARA_EVOLUIR})"

    def ao_feitico(self, j):
        comprar_duas(j)

    def _subir(self):
        if self.nivel == 1:
            self.nivel = 2
            self.nome = f"{Jesthar.nome}, o {self.TITULO}"
            log(f"{Jesthar.nome.upper()} VIROU O {self.TITULO.upper()}!")

    def _aplicar_debuff(self, alvos):
        for u in alvos:
            u.atk = max(0, u.atk - self.REDUCAO_ATK)
            u.rock_turno = True
            if u.atk < self.PODER_PARA_EVOLUIR:
                self._subir()

    def ao_entrar(self):
        if self.inimigo.mesa:
            log(f"{Jesthar.nome} toca um acorde intimidador (-{self.REDUCAO_ATK}/-0 nos inimigos)!")
            self._aplicar_debuff(list(self.inimigo.mesa))

    def ao_atacar(self, atacantes=None):
        self.atacou = True
        alvos = RNG.sample(self.inimigo.mesa, min(self.ALVOS_ATAQUE, len(self.inimigo.mesa)))
        if alvos:
            log(
                f"{Jesthar.nome} toca um solo avassalador (-{self.REDUCAO_ATK}/-0 em até {self.ALVOS_ATAQUE} inimigos)!"
            )
            self._aplicar_debuff(alvos)

    def pode_escolher_bloqueador(self):
        return self.nivel == 2

    def bloqueadores_elegiveis(self, inimigo, usados):
        return [u for u in inimigo.mesa if u.rock_turno and u not in usados and pode_bloquear(u, self)]


class Ragnar(Unidade):
    nome = "Ragnar"
    classe = "Patrulheiro"
    custo = 4
    atk = 2
    hp = 3
    img = "ragnar"
    heroi = True
    feitico_nome = "Caçada Implacável"
    golpes = 2
    golpes_dados = 0
    GOLPES_PARA_EVOLUIR, BONUS_ATK, BONUS_HP, BONUS_CONTRA_FERIDOS = 3, 1, 1, 1
    desc = (
        f"ATAQUE DUPLO: golpeia primeiro (rápido) e depois na etapa normal. NÍVEL 2: ao golpear "
        f"{GOLPES_PARA_EVOLUIR} vezes, vira {atk + BONUS_ATK}/{hp + BONUS_HP} e ganha "
        f"+{BONUS_CONTRA_FERIDOS} de dano contra criaturas já feridas."
    )

    def status(self):
        if self.nivel == 2:
            return f"Nível 2 - Ataque Duplo +{self.BONUS_CONTRA_FERIDOS} de dano vs feridos"
        return f"Nível 1 - golpes dados: {self.golpes_dados}/{self.GOLPES_PARA_EVOLUIR}"

    def ao_feitico(self, j):
        comprar_duas(j)

    def ao_golpear(self):
        self.golpes_dados += 1
        if self.nivel == 1 and self.golpes_dados >= self.GOLPES_PARA_EVOLUIR:
            self.nivel = 2
            self.atk += self.BONUS_ATK
            self.maxhp += self.BONUS_HP
            self.hp += self.BONUS_HP
            log(
                f"{self.nome.upper()} SUBIU DE NÍVEL ({Ragnar.atk + self.BONUS_ATK}/{Ragnar.hp + self.BONUS_HP})! "
                f"+{self.BONUS_CONTRA_FERIDOS} de dano contra criaturas feridas!"
            )

    def bonus(self, alvo):
        if self.nivel < 2 or alvo is None:
            return 0
        return self.BONUS_CONTRA_FERIDOS if alvo.hp < alvo.maxhp else 0


class Zephyr(Unidade):
    NOME_CURTO = "Zephyr"
    nome = f"{NOME_CURTO}, o Pequeno"
    classe = "Caçador de Monstros"
    custo = 1
    atk = 2
    hp = 2
    img = "zephyr"
    heroi = True
    feitico_nome = "Passo da Sombra"
    TITULO_NIVEL_3 = "Caçador Lendário"
    ATK_N2, HP_N2, ATK_N3, HP_N3 = 3, 4, 6, 7
    ABATES_N2, ABATES_N3 = 1, 2
    IMG_N2, IMG_N3 = "zephyr2", "zephyr3"
    desc = (
        f"NÍVEL 2: ao fazer {ABATES_N2} eliminação, vira {ATK_N2}/{HP_N2}. NÍVEL 3: ao eliminar no nível 2, "
        f"vira o {TITULO_NIVEL_3} {ATK_N3}/{HP_N3} com {Palavra.ESMAGAR.upper()}. "
        "Se não atacar, volta ao NÍVEL 2 e se cura completamente."
    )

    def status(self):
        if self.nivel == 1:
            return f"Nível 1 - abates: {self.kills}/{self.ABATES_N2}"
        if self.nivel == 2:
            return f"Nível 2 ({self.ATK_N2}/{self.HP_N2}) - falta 1 abate para Nível 3"
        return f"Nível 3 ({self.TITULO_NIVEL_3})"

    def ao_feitico(self, j):
        comprar_duas(j)

    def _definir_nivel_2(self):
        self.nivel = 2
        self.nome = Zephyr.nome
        self.atk = self.ATK_N2
        self.hp = self.maxhp = self.HP_N2
        self.kw.discard(Palavra.ESMAGAR)
        self.img = self.IMG_N2

    def ao_matar(self):
        if self.nivel == 1 and self.kills >= self.ABATES_N2:
            self._definir_nivel_2()
            log(f"{self.NOME_CURTO} abandonou a infância pela caçada! ({self.ATK_N2}/{self.HP_N2})")
        elif self.nivel == 2 and self.kills >= self.ABATES_N3:
            self.nivel = 3
            self.nome = f"{self.NOME_CURTO}, {self.TITULO_NIVEL_3}"
            self.atk = self.ATK_N3
            self.hp = self.maxhp = self.HP_N3
            self.kw.add(Palavra.ESMAGAR)
            self.img = self.IMG_N3
            log(f"{self.NOME_CURTO.upper()} SUBIU DE NÍVEL! {self.ATK_N3}/{self.HP_N3} com {Palavra.ESMAGAR}")

    def finalizar_turno(self):
        if self.nivel == 3 and not self.atacou:
            self._definir_nivel_2()
            log(f"{self.NOME_CURTO} voltou ao Nível 2 e se curou completamente ({self.ATK_N2}/{self.HP_N2})!")


class Keenan(Unidade):
    NOME_CURTO = "Keenan"
    nome = f"{NOME_CURTO}, o Bruxo"
    classe = "Bruxo"
    custo = 3
    atk = 4
    hp = 3
    img = "keenan"
    heroi = True
    feitico_nome = "Melodia Arcana"
    CLASSE_EVOLUIDA = "Bardo"
    DANO_PARA_EVOLUIR, ATK_BARDO, HP_BARDO, BONUS_ALIADOS = 2, 2, 7, 1
    desc = (
        f"Ao receber {DANO_PARA_EVOLUIR} de dano: vira {CLASSE_EVOLUIDA} ({ATK_BARDO}/{HP_BARDO}) e, "
        f"ao atacar, dá +{BONUS_ALIADOS}/+{BONUS_ALIADOS} a todos os aliados."
    )

    def status(self):
        if self.nivel == 2:
            return f"Forma: {self.CLASSE_EVOLUIDA} (inspira o time ao atacar)"
        return f"Forma: {self.classe} (dano recebido: {self.dano_sofrido}/{self.DANO_PARA_EVOLUIR})"

    def ao_feitico(self, j):
        comprar_duas(j)

    def ao_sofrer(self):
        if self.nivel == 1 and self.dano_sofrido >= self.DANO_PARA_EVOLUIR:
            self.nivel = 2
            self.nome = f"{self.NOME_CURTO}, o {self.CLASSE_EVOLUIDA}"
            self.classe = self.CLASSE_EVOLUIDA
            ganho = max(0, self.HP_BARDO - self.maxhp)
            self.atk = self.ATK_BARDO
            self.maxhp = max(self.maxhp, self.HP_BARDO)
            self.hp += ganho
            log(f"{self.NOME_CURTO} recuperou sua música e virou {self.CLASSE_EVOLUIDA}!")

    def ao_atacar(self, atacantes=None):
        self.atacou = True
        if self.nivel == 2:
            n = self.BONUS_ALIADOS
            log(f"{self.NOME_CURTO} inspira o time ao atacar: +{n}/+{n}!")
            for u in self.dono.mesa:
                if u is not self:
                    u.atk += n
                    u.hp += n
                    u.maxhp += n


class Michele(Unidade):
    nome = "Michele"
    classe = "Necromante"
    custo = 4
    atk = 2
    hp = 4
    img = "michele"
    heroi = True
    feitico_nome = "Pacto dos Ossos"
    TITULO = "Rainha dos Ossos"
    ESQUELETOS_PARA_EVOLUIR, BONUS_ATK, BONUS_HP = 3, 1, 2
    desc = (
        f"INVOCAÇÃO: no nível 1, todo turno invoca um {Esqueleto.nome} {Esqueleto.atk}/{Esqueleto.hp}. "
        f"NÍVEL 2: ao ver {ESQUELETOS_PARA_EVOLUIR} {Esqueleto.nome}s vivos em campo, vira a {TITULO} "
        f"({atk + BONUS_ATK}/{hp + BONUS_HP}) e, ao atacar, invoca {NuvemFofa.nome} "
        f"({NuvemFofa.atk}/{NuvemFofa.hp}) atacando à sua esquerda."
    )

    def _esq_vivos(self):
        return sum(1 for u in self.dono.mesa if isinstance(u, Esqueleto)) if self.dono else 0

    def status(self):
        if self.nivel == 2:
            return f"Nível 2 ({self.TITULO})"
        return (
            f"Nível 1 - {Esqueleto.nome.lower()}s vivos: {self._esq_vivos()}/{self.ESQUELETOS_PARA_EVOLUIR}"
        )

    def ao_feitico(self, j):
        comprar_duas(j)

    def checar_evolucao(self):
        if self.nivel == 1 and self._esq_vivos() >= self.ESQUELETOS_PARA_EVOLUIR:
            self.nivel = 2
            self.nome = f"{Michele.nome}, {self.TITULO}"
            self.atk += self.BONUS_ATK
            self.maxhp += self.BONUS_HP
            self.hp += self.BONUS_HP
            log(
                f"{Michele.nome.upper()} VIU {self.ESQUELETOS_PARA_EVOLUIR} {Esqueleto.nome.upper()}S E SUBIU DE NÍVEL!"
            )

    def ao_aliado_entrar(self, aliado):
        self.checar_evolucao()

    def inicio_turno(self):
        if self.nivel == 1:
            e = Esqueleto()
            log(f"{Michele.nome} invoca {e.nome}!")
            self.dono.invocar(e)
            self.checar_evolucao()

    def ao_atacar(self, atacantes=None):
        self.atacou = True
        if self.nivel == 2:
            nuvem = NuvemFofa()
            nuvem.dono = self.dono
            if len(self.dono.mesa) < MAX_MESA:
                idx_m = self.dono.mesa.index(self) if self in self.dono.mesa else len(self.dono.mesa)
                self.dono.mesa.insert(idx_m, nuvem)
                if atacantes is not None and self in atacantes:
                    atacantes.insert(atacantes.index(self), nuvem)
                nuvem.ao_entrar()
                log(f"{Michele.nome} invoca {nuvem.nome} ({nuvem.atk}/{nuvem.hp}) atacando à sua esquerda!")
            else:
                PEND.append(
                    {
                        "t": Pendencia.INVOCACAO,
                        "j": self.dono,
                        "u": nuvem,
                        "atq_ref": self,
                        "atq_lista": atacantes,
                    }
                )
                log(f"Mesa cheia! {self.dono.nome} decide o destino de {nuvem.nome}.")
                avancar_pend()

    def redirecionar_dano(self, n, fonte=None, _obs=None):
        while n > 0:
            nuvem = next((u for u in self.dono.mesa if isinstance(u, NuvemFofa) and u.hp > 0), None)
            if not nuvem:
                break
            if Palavra.BARREIRA in nuvem.kw:
                nuvem.kw.discard(Palavra.BARREIRA)
                log(f"A barreira de {nuvem.nome} absorveu o dano no lugar de {self.nome}!")
                if _obs is not None:
                    _obs["nuvens"].append((nuvem, 0, True))
                return 0
            abs_dmg = min(n, nuvem.hp)
            n -= abs_dmg
            log(f"{nuvem.nome} absorve {abs_dmg} de dano no lugar de {self.nome}!")
            if _obs is not None:
                _obs["nuvens"].append((nuvem, abs_dmg, False))
            ferir(nuvem, abs_dmg, fonte, _obs)
            if n <= 0 or self not in self.dono.mesa:
                return 0
        return n

    def escudo_extra(self):
        return sum(u.hp for u in self.dono.mesa if isinstance(u, NuvemFofa))


class Aelarion(Unidade):
    nome = "Aelarion"
    classe = "Profanador"
    custo = 5
    atk = 1
    hp = 2
    img = "Aelarion"
    heroi = True
    feitico_nome = "Reanimação inexcrupulosa"
    cor = (120, 60, 140)
    desc = (
        "Ao entrar e ao atacar: pode sacrificar outra criatura aliada para criar uma Invocação "
        "com os mesmos atributos e textos ('reerguido')."
    )

    def ao_feitico(self, j):
        comprar_duas(j)

    def _solicitar_sacrificio(self, atacantes=None):
        if not self.dono or not any(u is not self for u in self.dono.mesa):
            return
        PEND.append(
            {
                "t": Pendencia.SACRIFICIO,
                "j": self.dono,
                "src": self,
                "atq_lista": atacantes,
                "criar_invocacao": Reerguido,
            }
        )
        log(f"{self.nome}: escolha um aliado para sacrificar e reerguer (ou pule).")
        avancar_pend()

    def ao_entrar(self):
        self._solicitar_sacrificio()

    def ao_atacar(self, atacantes=None):
        self.atacou = True
        self._solicitar_sacrificio(atacantes)


HEROIS = [Loch, Jesthar, Ragnar, Zephyr, Keenan, Michele, Aelarion]
