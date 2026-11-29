#!/usr/bin/env python3
"""ORDEM DO FLUXO - card game gráfico (pygame) inspirado em Legends of Runeterra.

Estrutura modular:
- `constantes.py`: constantes, enums, RNG, logs e utilitários.
- `cartas_base.py`: classes base `Unidade`, `Invocacao`, `Feitico`, `Lacaio` e efeitos.
- `herois.py`: heróis colecionáveis (adicione novos heróis aqui).
- `lacaios.py`: lacaios colecionáveis (adicione novos lacaios aqui).
- `invocacoes.py`: invocações/fichas (adicione novas invocações aqui).
- `feiticos.py`: feitiços avulsos e efeito padrão de feitiço de herói.
- `combate.py`: motor de combate, dano, turnos, pendências e `Jogador`.
- `catalogo.py`: fábrica de cartas, validação e salvamento de decks.
- `rede.py`: camada TCP para partidas PvP.
"""

import os
import random
import sys

import pygame

import constantes
from cartas_base import Feitico
from catalogo import (
    EH_HEROI,
    FAB,
    ORDEM,
    carregar_deck,
    carregar_decks_salvos,
    deck_aleatorio,
    deck_valido,
    expandir,
    lim_carta,
    lista_imagens,
    n_herois,
    salvar_deck,
    salvar_decks_salvos,
)
from combate import (
    Jogador,
    _snap_combate,
    avancar_pend,
    bloqueios_ia,
    erro_carta,
    inicio_turno,
    pode_bloquear,
    resolver,
    resolver_pend,
)
from constantes import (
    BOTAO_DECK,
    CARTAS_FEITICO,
    DIR,
    FX_EVENTOS,
    HIST,
    KWD,
    LIM_HEROI,
    LIM_LACAIO,
    LOG,
    MAO_INICIAL,
    MAX_DECKS_SALVOS,
    MAX_HEROIS,
    MAX_MANA,
    MAX_MAO,
    MAX_MESA,
    MAX_NOME_DECK,
    NEXUS,
    NOME_DECK_PADRAO,
    NOME_IA,
    NOME_LOCAL,
    NOME_REMOTO,
    PEND,
    PORTA,
    RNG,
    TAM_DECK,
    Acao,
    Controle,
    Etapa,
    Fim,
    Pendencia,
    Tela,
    Tipo,
    log,
    slug,
    valor,
)
from rede import Rede, codificar, decodificar, ip_local


class App:
    # 4 zonas do tabuleiro (de cima para baixo):
    # Banco Oponente -> Zona de Combate Oponente -> Minha Zona de Combate -> Meu Banco
    R_BANCO_OP = pygame.Rect(16, 52, 976, 112)
    R_COMB_OP = pygame.Rect(16, 168, 976, 114)
    R_COMB_EU = pygame.Rect(16, 286, 976, 114)
    R_BANCO_EU = pygame.Rect(16, 404, 976, 114)
    CW, CH, CSTEP = 82, 106, 98

    def __init__(self):
        pygame.init()
        self.tela = pygame.display.set_mode((1280, 760))
        pygame.display.set_caption("Ordem do Fluxo")
        self.rel = pygame.time.Clock()
        self.fontes, self.imgs = {}, {}
        self.fase = Tela.MENU
        self.msg = ""
        self._img_paths = self._indexar_imgs()
        self.modelos = {i: FAB[i]() for i in ORDEM}
        self.deck = carregar_deck()
        self.decks_salvos = carregar_decks_salvos()
        self.deck_nome = NOME_DECK_PADRAO
        self.deck_carregado = None
        self.confirmar_sobrescrever = None
        self.editando_nome = False
        self.deck_msg = ""
        self.modo_pendente = "ia"
        self.B1, self.B2 = pygame.Rect(1022, 622, 244, 40), pygame.Rect(1022, 670, 244, 40)
        self.rede = None
        self.papel = 0
        self.seed = 0
        self.hello = False
        self.entrada = ""
        self.codigo = ""
        self.ip = ""
        self.J, self.eu, self.op = [], None, None
        self.zerar_partida()
        self.vol, self.musica_ok, self.arrasta = 0.3, False, False
        self.iniciar_musica()

    def _indexar_imgs(self):
        idx = {}
        dirs = (DIR, os.path.join(DIR, "assets", "lacaios"), os.path.join(DIR, "assets"))
        for d in dirs:
            if not os.path.isdir(d):
                continue
            for fn in os.listdir(d):
                stem, ext = os.path.splitext(fn)
                if ext.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    p = os.path.join(d, fn)
                    idx[stem.lower()] = p
                    idx.setdefault(slug(stem), p)
        return idx

    # --- música e volume
    def iniciar_musica(self):
        for d in (os.path.join(DIR, "assets"), DIR):
            for e in (".ogg", ".mp3", ".wav"):
                p = os.path.join(d, "musica" + e)
                if not os.path.exists(p):
                    continue
                try:
                    if not pygame.mixer.get_init():
                        pygame.mixer.init()
                    pygame.mixer.music.load(p)
                    pygame.mixer.music.set_volume(self.vol)
                    pygame.mixer.music.play(-1)
                    self.musica_ok = True
                    return
                except (pygame.error, OSError):
                    pass

    def r_vol(self):
        return (
            pygame.Rect(1082, 732, 136, 10)
            if self.fase not in Tela.FORA_DA_PARTIDA
            else pygame.Rect(95, 738, 150, 10)
        )

    def set_vol(self, v):
        self.vol = min(1.0, max(0.0, v))
        if self.musica_ok:
            try:
                pygame.mixer.music.set_volume(self.vol)
            except pygame.error:
                pass

    def desenhar_vol(self):
        r = self.r_vol()
        T = self.tela
        cor = (230, 190, 80) if self.musica_ok else (120, 120, 130)
        pygame.draw.rect(T, (52, 46, 68), r, border_radius=5)
        pygame.draw.rect(
            T,
            (165, 120, 35) if self.musica_ok else (90, 90, 100),
            (r.x, r.y, int(r.w * self.vol), r.h),
            border_radius=5,
        )
        pygame.draw.circle(T, cor, (r.x + int(r.w * self.vol), r.centery), 7)
        self.txt("Música" if self.musica_ok else "Sem som", 12, cor, (r.x - 56, r.y - 2))
        self.txt(f"{round(self.vol * 100)}%", 12, cor, (r.right + 12, r.y - 2))

    def zerar_partida(self):
        self.vez, self.sub, self.atacantes, self.pares, self.podebl = 0, Etapa.PRINCIPAL, [], {}, False
        self.sel, self.bsel, self.bl_tmp, self.res, self.perdedor, self.motivo = [], None, {}, None, None, ""
        self.forcados, self.rock_pend, self.pos_atq_pend = {}, [], False
        self.drag = None
        self.drag_bloq = None
        self.anim = None
        self.fx = []
        self.card_pos = {}
        self.nexus_pos = {}
        FX_EVENTOS.clear()

    # --- helpers de desenho
    def f(self, sz, b=False):
        k = (max(8, int(sz)), b)
        if k not in self.fontes:
            self.fontes[k] = pygame.font.SysFont("arial,helvetica,dejavusans", k[0], b)
        return self.fontes[k]

    def txt(self, t, sz, col, pos, c=False, b=False):
        im = self.f(sz, b).render(t, True, col)
        r = im.get_rect(center=pos) if c else im.get_rect(topleft=pos)
        self.tela.blit(im, r)
        return r

    @staticmethod
    def quebra(f, t, w):
        ls, linha = [], ""
        for p in t.split():
            if linha and f.size(linha + " " + p)[0] > w:
                ls.append(linha)
                linha = p
            else:
                linha = (linha + " " + p).strip()
        return ls + [linha]

    def img(self, k, size):
        key = (k, size)
        if key not in self.imgs:
            im = None
            p = (self._img_paths.get(k.lower()) or self._img_paths.get(slug(k))) if k else None
            if k and not p:
                self._img_paths = self._indexar_imgs()
                p = self._img_paths.get(k.lower()) or self._img_paths.get(slug(k))
            if p and os.path.exists(p):
                try:
                    im = pygame.image.load(p).convert()
                except (pygame.error, OSError):
                    log(f"Imagem inválida: {os.path.basename(p)}")
            if im:
                iw, ih = im.get_size()
                sc = max(size[0] / iw, size[1] / ih)
                im = pygame.transform.smoothscale(im, (int(iw * sc) + 1, int(ih * sc) + 1))
                out = pygame.Surface(size)
                out.blit(im, ((size[0] - im.get_width()) // 2, 0))
                im = out
            self.imgs[key] = im
        return self.imgs[key]

    def _desenhar_art_fallback(self, u, art, k):
        T = self.tela
        pygame.draw.rect(T, u.cor, art)
        self.txt(u.nome[0], 36 * k, (255, 255, 255), art.center, True, True)

    def _vis_carta(self, u, w=None):
        if isinstance(u, Feitico):
            return u
        if w == "mao" and self.eu and u.eh_feitico(self.eu):
            return u.como_feitico()
        return u

    def _sombra_carta(self, r, alpha=110, raio=8):
        sh = pygame.Surface((r.w + 6, r.h + 6), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, alpha), (3, 4, r.w, r.h), border_radius=raio)
        self.tela.blit(sh, (r.x - 1, r.y))

    def carta(self, u, r, borda=None, stats=None, sombra=True):
        T, k = self.tela, r.w / 104
        m = max(2, int(4 * k))
        rad = max(5, int(8 * k))
        if sombra:
            self._sombra_carta(r, 95, rad)
        eh_f = isinstance(u, Feitico)
        atk = stats["atk"] if stats else u.atk
        hp = stats["hp"] if stats else u.hp
        maxhp = stats["maxhp"] if stats else u.maxhp
        kw = stats["kw"] if stats else u.kw
        bg = (
            (46, 26, 66)
            if eh_f
            else ((36, 30, 50) if u.heroi else ((26, 38, 52) if u.invocacao else (30, 26, 40)))
        )
        pygame.draw.rect(T, bg, r, border_radius=rad)
        art = pygame.Rect(r.x + m, r.y + m, r.w - 2 * m, int(r.h * 0.50))
        im = self.img(u.img, art.size) if u.img else None
        if im:
            T.blit(im, art)
        else:
            self._desenhar_art_fallback(u, art, k)
        pygame.draw.rect(T, (255, 255, 255), art, 1)
        bcol = borda or (
            (190, 100, 245)
            if eh_f
            else ((225, 185, 65) if u.heroi else ((130, 195, 240) if u.invocacao else (115, 115, 138)))
        )
        pygame.draw.rect(T, bcol, r, max(2, int(3.5 * k)) if borda else 2, border_radius=rad)
        if eh_f or u.invocacao:
            tag_r = pygame.Rect(r.x + int(22 * k), art.bottom - int(13 * k), r.w - int(28 * k), int(12 * k))
            pygame.draw.rect(T, (95, 40, 130) if eh_f else (35, 70, 105), tag_r, border_radius=3)
            self.txt(
                (Tipo.FEITICO if eh_f else Tipo.INVOCACAO).upper(),
                8 * k,
                (240, 200, 255) if eh_f else (185, 230, 255),
                tag_r.center,
                True,
                True,
            )
        if u.assustado and stats is None and not eh_f:
            medo_r = pygame.Rect(r.right - int(40 * k), r.y + int(4 * k), int(36 * k), int(13 * k))
            pygame.draw.rect(T, (150, 40, 60), medo_r, border_radius=3)
            self.txt("MEDO", 8 * k, (255, 225, 225), medo_r.center, True, True)
        y = art.bottom + int(9 * k)
        for linha in self.quebra(self.f(10.5 * k, True), u.nome, r.w - 2 * m)[:2]:
            self.txt(linha, 10.5 * k, (244, 240, 228), (r.centerx, y), True, True)
            y += int(11 * k)
        sub_txt = f"Compre {CARTAS_FEITICO} cartas" if eh_f else (", ".join(sorted(kw)) or u.classe)
        self.txt(
            sub_txt, 8.5 * k, (218, 165, 255) if eh_f else (150, 205, 255), (r.centerx, y + int(2 * k)), True
        )
        hp_col = (230, 65, 65) if hp < maxhp else (190, 42, 46)
        circs = [((r.x + 15 * k, r.y + 15 * k), (125, 60, 210) if eh_f else (42, 95, 210), u.custo)]
        if not eh_f:
            circs += [
                ((r.x + 16 * k, r.bottom - 16 * k), (212, 168, 32), atk),
                ((r.right - 16 * k, r.bottom - 16 * k), hp_col, hp),
            ]
        for (cx, cy), col, v in circs:
            crad = max(7, int(12.5 * k))
            pygame.draw.circle(T, col, (int(cx), int(cy)), crad)
            pygame.draw.circle(T, (15, 12, 20), (int(cx), int(cy)), crad, 2)
            self.txt(str(v), 14 * k, (255, 255, 255), (cx, cy), True, True)

    def botao(self, r, t, ativo=True, sz=18, col_at=(160, 115, 35)):
        mx, my = pygame.mouse.get_pos()
        hov = ativo and r.collidepoint(mx, my)
        cor = tuple(min(255, c + 26) for c in col_at) if hov else (col_at if ativo else (48, 44, 60))
        pygame.draw.rect(self.tela, cor, r, border_radius=8)
        pygame.draw.rect(
            self.tela, (238, 198, 102) if ativo else (78, 72, 96), r, 2 if hov else 1, border_radius=8
        )
        self.txt(t, sz, (255, 255, 255) if ativo else (138, 138, 155), r.center, True, True)

    # --- layout do jogo (4 zonas: banco op, combate op, meu combate, meu banco)
    def _fila_rect(self, n, i, y):
        x0 = self.R_COMB_EU.centerx - (n * self.CSTEP - (self.CSTEP - self.CW)) // 2
        return pygame.Rect(x0 + i * self.CSTEP, y, self.CW, self.CH)

    def _comb_pares(self):
        """Retorna (dono_atq, atq, bl) para combate/revisão/resultado/bloqueio."""
        if self.res:
            return self.res[:3]
        att = self.J[self.vez]
        bl = self.bl_tmp if self.sub == Etapa.BLOQUEIO else self.pares
        return att, self.atacantes, bl

    def _em_combate_ativo(self):
        return bool(self.anim or self.res or self.sub in (Etapa.BLOQUEIO, Etapa.REVISAO, Etapa.ROCK) or self.atacantes)

    def _listas_visuais(self):
        """Retorna (op_banco, op_comb, eu_comb, eu_banco, slots_comb) para as 4 zonas."""
        att = self.J[self.vez]
        e, p = self.op, self.eu
        if self.sub == Etapa.PRINCIPAL and not self.atacantes and not self.res:
            if att is p:
                atq = [u for u in self.sel if u in p.mesa]
                return e.mesa, [], atq, [u for u in p.mesa if u not in atq], []
            return e.mesa, [], [], p.mesa, []
        j_atq, atq, bl = self._comb_pares()
        bloq_set = set(bl.values())
        if j_atq is p:
            op_comb_slots = [(a, bl.get(a)) for a in atq]
            eu_comb = [u for u in atq if self.res or u in p.mesa]
            op_b = [u for u in e.mesa if u not in bloq_set]
            eu_b = [u for u in p.mesa if u not in set(atq)]
            return op_b, op_comb_slots, eu_comb, eu_b, op_comb_slots
        eu_comb_slots = [(a, bl.get(a)) for a in atq]
        op_comb = [u for u in atq if self.res or u in e.mesa]
        op_b = [u for u in e.mesa if u not in set(atq)]
        eu_b = [u for u in p.mesa if u not in bloq_set]
        return op_b, op_comb, eu_comb_slots, eu_b, eu_comb_slots

    def _rect_slot_comb(self, j, n, i):
        y = self.R_COMB_OP.y + 4 if j is self.op else self.R_COMB_EU.y + 4
        return self._fila_rect(n, i, y)

    def r_mesa(self, j, i):
        u = j.mesa[i]
        op_b, op_c, eu_c, eu_b, _ = self._listas_visuais()
        if self.sub == Etapa.PRINCIPAL and not self.atacantes and not self.res:
            if j is self.eu and u in eu_c:
                return self._rect_slot_comb(j, len(eu_c), eu_c.index(u))
            lista = op_b if j is self.op else eu_b
            y = self.R_BANCO_OP.y + 3 if j is self.op else self.R_BANCO_EU.y + 4
            return self._fila_rect(len(lista), lista.index(u) if u in lista else i, y)
        j_atq, atq, bl = self._comb_pares()
        if j is j_atq and u in atq:
            return self._rect_slot_comb(j, len(atq), atq.index(u))
        for idx, a in enumerate(atq):
            if bl.get(a) is u:
                return self._rect_slot_comb(j, len(atq), idx)
        lista = op_b if j is self.op else eu_b
        y = self.R_BANCO_OP.y + 3 if j is self.op else self.R_BANCO_EU.y + 4
        return self._fila_rect(len(lista), lista.index(u) if u in lista else i, y)

    def _idx_insercao_atq(self, mx, ignorar=None):
        atq = [u for u in self.sel if u in self.eu.mesa and u is not ignorar]
        for idx, u in enumerate(atq):
            r = self._rect_slot_comb(self.eu, len(atq), idx)
            if mx < r.centerx:
                return idx
        return len(atq)

    def r_mao(self, i, mx=None, my=None):
        n = len(self.eu.mao)
        step = 116
        x0 = self.R_COMB_EU.centerx - (n * step - 8) // 2
        r = pygame.Rect(x0 + i * step, 588, 108, 148)
        if mx is not None and my is not None and r.collidepoint(mx, my) and not (self.drag or self.drag_bloq):
            r.y -= 12
        return r

    def alvos(self):
        mx, my = pygame.mouse.get_pos()
        if self._em_combate_ativo():
            j_atq, atq, bl = self._comb_pares()
            op_b, _, _, eu_b, _ = self._listas_visuais()
            out = [(u, self._fila_rect(len(op_b), i, self.R_BANCO_OP.y + 3), "op") for i, u in enumerate(op_b)]
            out += [(u, self._fila_rect(len(eu_b), i, self.R_BANCO_EU.y + 4), "eu") for i, u in enumerate(eu_b)]
            w_atq = "eu" if j_atq is self.eu else "op"
            w_def = "op" if j_atq is self.eu else "eu"
            for i, a in enumerate(atq):
                if self.res or a in j_atq.mesa:
                    out.append((a, self._rect_slot_comb(j_atq, len(atq), i), w_atq))
                b = bl.get(a)
                if b and (self.res or b in j_atq.oponente.mesa):
                    out.append((b, self._rect_slot_comb(j_atq.oponente, len(atq), i), w_def))
            return out + [(u, self.r_mao(i, mx, my), "mao") for i, u in enumerate(self.eu.mao)]
        op_b, _, eu_c, eu_b, _ = self._listas_visuais()
        out = [(u, self._fila_rect(len(op_b), i, self.R_BANCO_OP.y + 3), "op") for i, u in enumerate(op_b)]
        out += [(u, self._fila_rect(len(eu_b), i, self.R_BANCO_EU.y + 4), "eu") for i, u in enumerate(eu_b)]
        out += [(u, self._rect_slot_comb(self.eu, len(eu_c), i), "eu") for i, u in enumerate(eu_c)]
        return out + [(u, self.r_mao(i, mx, my), "mao") for i, u in enumerate(self.eu.mao)]

    # ------------------------------------------------------------ INÍCIO DE PARTIDA
    def novo_jogo(self, decks, ctrls, nomes, seed):
        RNG.seed(seed)
        LOG.clear()
        HIST.clear()
        PEND.clear()
        self.zerar_partida()
        self.J = [Jogador(nomes[i], ctrls[i], decks[i], FAB) for i in (0, 1)]
        self.J[0].oponente, self.J[1].oponente = self.J[1], self.J[0]
        self.eu = next(j for j in self.J if j.ctrl == Controle.LOCAL)
        self.op = self.eu.oponente
        self.fase = Tela.JOGO
        try:
            for p in self.J:
                for _ in range(MAO_INICIAL):
                    p.comprar()
            inicio_turno(self.J[0])
            avancar_pend()
        except Fim as f:
            self.perdedor = f.args[0]

    def iniciar_ia(self):
        self.novo_jogo(
            (expandir(self.deck), expandir(deck_aleatorio())),
            (Controle.LOCAL, Controle.IA),
            (NOME_LOCAL, NOME_IA),
            random.randrange(2**31),
        )

    def iniciar_pvp(self, dop, seed):
        host = self.papel == 0
        a, b = expandir(self.deck), expandir(dop)
        self.novo_jogo(
            (a, b) if host else (b, a),
            (Controle.LOCAL, Controle.REMOTO) if host else (Controle.REMOTO, Controle.LOCAL),
            (NOME_LOCAL, NOME_REMOTO) if host else (NOME_REMOTO, NOME_LOCAL),
            seed,
        )

    def fechar_rede(self):
        if self.rede:
            self.rede.fechar()
        self.rede = None

    # ------------------------------------------------------------ REGRAS DE TURNO (estado compartilhado)
    def decisor(self):
        att = self.J[self.vez]
        return att if att.oponente.ctrl == Controle.IA else att.oponente

    def ator(self, k):
        """Quem pode executar a ação k agora (None = ninguém)."""
        if PEND:
            h = PEND[0]
            esperada = {
                Pendencia.INVOCACAO: Acao.SUBSTITUIR,
                Pendencia.DESCARTE: Acao.DESCARTAR,
                Pendencia.SACRIFICIO: Acao.SACRIFICAR,
            }[h["t"]]
            return h["j"] if k == esperada else None
        att = self.J[self.vez]
        if self.sub == Etapa.PRINCIPAL:
            if k == Acao.ATACAR and att.atacou_turno:
                return None
            if k in (Acao.JOGAR, Acao.ATACAR, Acao.FIM):
                return att
        if self.sub == Etapa.ROCK and k == Acao.ROCK:
            return att
        if self.sub == Etapa.BLOQUEIO and k == Acao.BLOQUEAR:
            return att.oponente
        if self.sub == Etapa.REVISAO and k in (Acao.CONFIRMAR, Acao.REFAZER):
            return self.decisor()

    def emitir(self, a):
        """Ação do jogador local: valida, envia ao oponente (PvP) e aplica."""
        if self.perdedor is not None or self.ator(a["k"]) is not self.eu:
            return
        if self.rede:
            self.rede.enviar(a)
        self.executar(a)

    def executar(self, a):
        try:
            self.aplicar(a)
        except Fim as f:
            self.perdedor = f.args[0]

    def _rock_eligiveis(self, u_forca, d):
        usados = set(self.forcados.values())
        return u_forca.bloqueadores_elegiveis(d, usados)

    def _avancar_rock(self, att, d):
        while self.rock_pend:
            u_f = self.rock_pend[0]
            if u_f in att.mesa and u_f in self.atacantes and self._rock_eligiveis(u_f, d):
                if att.ctrl == Controle.IA:
                    self.rock_pend.pop(0)
                    el = self._rock_eligiveis(u_f, d)
                    melhor = min(el, key=lambda u: (u.atk, u.hp))
                    if melhor.atk < u_f.hp or melhor.hp <= u_f.atk:
                        self.forcados[u_f] = melhor
                        log(f"{u_f.nome} força {melhor.nome} a bloqueá-lo!")
                else:
                    self.sub = Etapa.ROCK
                    return
            else:
                self.rock_pend.pop(0)
        rest_atq = [a for a in self.atacantes if a not in self.forcados]
        livres = [b for b in d.mesa if b not in self.forcados.values()]
        self.podebl = any(pode_bloquear(b, a) for b in livres for a in rest_atq)
        if d.ctrl == Controle.IA:
            self.pares = bloqueios_ia(d, self.atacantes, self.forcados)
            self.bl_tmp, self.bsel = {}, None
            self.sub = Etapa.REVISAO
        elif self.podebl:
            self.bl_tmp, self.bsel = dict(self.forcados), None
            self.sub = Etapa.BLOQUEIO
        else:
            self.pares = dict(self.forcados)
            self.bl_tmp, self.bsel = {}, None
            self.sub = Etapa.REVISAO

    def aplicar(self, a):
        self.anim = None
        k = a["k"]
        att = self.J[self.vez]
        dfn = att.oponente
        if k in (Acao.SUBSTITUIR, Acao.DESCARTAR, Acao.SACRIFICAR):
            resolver_pend(int(a["i"]))
        elif k == Acao.JOGAR:
            c = att.mao[a["i"]]
            if not erro_carta(att, c):
                att.jogar(c)
        elif k == Acao.ATACAR:
            if att.atacou_turno:
                return
            sel = []
            for i in a["l"]:
                u = att.mesa[i]
                if u.pode_atacar and u not in sel:
                    sel.append(u)
            if sel:
                self.declarar(sel)
        elif k == Acao.ROCK:
            if not self.rock_pend:
                return
            u_f = self.rock_pend.pop(0)
            bi = int(a["i"])
            if 0 <= bi < len(dfn.mesa):
                b = dfn.mesa[bi]
                if b in self._rock_eligiveis(u_f, dfn):
                    self.forcados[u_f] = b
                    log(f"{u_f.nome} força {b.nome} a bloqueá-lo!")
            self._avancar_rock(att, dfn)
        elif k == Acao.BLOQUEAR:
            self.pares = dict(self.forcados)
            usados = list(self.forcados.values())
            for ai, bi in a["m"]:
                at, b = self.atacantes[ai], dfn.mesa[bi]
                if at not in self.forcados and b not in usados and pode_bloquear(b, at):
                    self.pares[at] = b
                    usados.append(b)
            self.bl_tmp, self.bsel = {}, None
            self.sub = Etapa.REVISAO
        elif k == Acao.REFAZER:
            if self.decisor() is dfn and self.podebl:
                self.sub, self.pares, self.bl_tmp, self.bsel = Etapa.BLOQUEIO, {}, dict(self.forcados), None
        elif k == Acao.CONFIRMAR:
            i0 = len(HIST)
            atq, pares = self.atacantes, self.pares
            su0, sn0 = _snap_combate(self.J, atq + [b for b in pares.values() if b])
            obs_comb = {"passos": [], "J": self.J}
            self.atacantes, self.pares, self.bl_tmp, self.bsel, self.forcados, self.rock_pend, self.sub = (
                [],
                {},
                {},
                None,
                {},
                [],
                Etapa.PRINCIPAL,
            )
            try:
                constantes.COMBATE_OBS = obs_comb
                resolver(att, atq, pares)
            finally:
                constantes.COMBATE_OBS = None
                self.res = (att, atq, pares, HIST[i0:])
                if obs_comb["passos"] and self.fase == Tela.JOGO:
                    self.anim = {
                        "passos": obs_comb["passos"],
                        "idx": 0,
                        "t0": pygame.time.get_ticks(),
                        "su0": su0,
                        "sn0": sn0,
                        "dur": 520,
                        "fx_feito": set(),
                    }
            if att.ctrl == Controle.IA:
                self.passar_turno()
        elif k == Acao.FIM:
            self.passar_turno()
        avancar_pend()
        if self.pos_atq_pend and not PEND:
            self._finalizar_declarar(self.J[self.vez], self.J[self.vez].oponente)
        self.sel = [u for u in self.sel if u in self.eu.mesa]

    def _finalizar_declarar(self, att, d):
        self.pos_atq_pend = False
        self.rock_pend = [
            a for a in self.atacantes if a.pode_escolher_bloqueador() and a in att.mesa
        ]
        self._avancar_rock(att, d)

    def declarar(self, sel):
        att = self.J[self.vez]
        d = att.oponente
        att.atacou_turno = True
        log(f"{att.nome} ataca!")
        self.atacantes, self.pares, self.sel, self.bl_tmp, self.bsel = list(sel), {}, [], {}, None
        self.forcados = {}
        for a in list(sel):
            if a in att.mesa:
                a.ao_atacar(self.atacantes)
        avancar_pend()
        if PEND:
            self.pos_atq_pend = True
        else:
            self._finalizar_declarar(att, d)

    def passar_turno(self):
        j_saindo = self.J[self.vez]
        for u in list(j_saindo.mesa):
            u.finalizar_turno()
        for p in self.J:
            for u in p.mesa:
                u.rock_turno = False
        self.vez = 1 - self.vez
        self.sel = []
        self.sub = Etapa.PRINCIPAL
        self.bl_tmp, self.bsel, self.forcados, self.rock_pend, self.pos_atq_pend = {}, None, {}, [], False
        j = self.J[self.vez]
        inicio_turno(j)
        if j.ctrl == Controle.IA:
            self.turno_ia(j)

    def turno_ia(self, ia):
        op = ia.oponente
        avancar_pend()
        for c in sorted(ia.mao, key=lambda c: -c.custo):
            if (
                c in ia.mao
                and not erro_carta(ia, c)
                and (
                    isinstance(c, Feitico)
                    or c.eh_feitico(ia)
                    or len(ia.mesa) < MAX_MESA
                    or valor(c) > valor(min(ia.mesa, key=valor))
                )
            ):
                ia.jogar(c)
                avancar_pend()
        bl = [u for u in op.mesa if not u.assustado]
        sel = [
            u
            for u in ia.mesa
            if u.pode_atacar and (not bl or u.hp > max(b.atk for b in bl) or RNG.random() < 0.35)
        ]
        if sel and not ia.atacou_turno:
            self.declarar(sel)
        else:
            self.passar_turno()

    # ------------------------------------------------------------ REDE: mensagens
    def rede_poll(self):
        r = self.rede
        if not r:
            return
        if self.fase in (Tela.HOST, Tela.ENTRAR):
            if r.estado == "erro":
                self.msg = r.erro
                self.fechar_rede()
                self.fase = Tela.PVP if self.fase == Tela.HOST else Tela.ENTRAR
                return
            if r.estado == "ok" and not self.hello:
                self.hello = True
                m = {"k": Acao.DECK, "d": self.deck}
                if self.papel == 0:
                    m["seed"] = self.seed
                r.enviar(m)
        while self.rede and not self.rede.q.empty():
            self.receber(self.rede.q.get_nowait())

    def receber(self, m):
        k = m.get("k")
        if self.fase in (Tela.HOST, Tela.ENTRAR):
            if k == Acao.DESCONECTOU:
                self.msg = "A conexão caiu."
                self.fechar_rede()
                self.fase = Tela.PVP
            elif k == Acao.DECK:
                seed = m.get("seed", self.seed)
                if not deck_valido(m.get("d")) or not isinstance(seed, int):
                    self.msg = "O oponente enviou um deck inválido."
                    self.fechar_rede()
                    self.fase = Tela.PVP
                else:
                    self.iniciar_pvp(m["d"], seed)
        elif self.fase == Tela.JOGO:
            if k == Acao.DESCONECTOU:
                if self.perdedor is None:
                    self.perdedor, self.motivo = self.op, "O oponente desconectou."
            elif self.perdedor is None and isinstance(k, str) and self.ator(k) is self.op:
                try:
                    self.executar(m)
                except (KeyError, IndexError, TypeError, ValueError):
                    pass

    # ------------------------------------------------------------ CLIQUES E ARRASTO
    def btn_menu(self, i):
        return pygame.Rect(490, 250 + i * 80, 300, 56)

    def clique(self, pos, botao=1):
        f = self.fase
        if botao == 1 and self.r_vol().inflate(16, 20).collidepoint(pos):
            self.arrasta = True
            self.set_vol((pos[0] - self.r_vol().x) / self.r_vol().w)
            return
        if f == Tela.MENU:
            self.clique_menu(pos)
        elif f == Tela.ESCOLHER_DECK:
            self.clique_escolher_deck(pos)
        elif f == Tela.DECK:
            self.clique_deck(pos, botao)
        elif f in Tela.SALAS:
            self.clique_pvp(pos)
        elif botao == 1:
            self.clique_jogo(pos)

    def _decks_validos(self):
        return sorted((n, d) for n, d in self.decks_salvos.items() if sum(d.values()) == TAM_DECK)[:MAX_DECKS_SALVOS]

    def _rects_escolher_deck(self):
        validos = self._decks_validos()
        linhas = [pygame.Rect(320, 152 + i * 68, 640, 56) for i in range(len(validos))]
        r_criar = pygame.Rect(460, 356, 360, 48)
        r_editar = pygame.Rect(320, 650, 305, 44)
        r_voltar = pygame.Rect(655, 650, 305, 44) if validos else pygame.Rect(500, 650, 280, 44)
        return validos, linhas, r_criar, r_editar, r_voltar

    def clique_menu(self, pos):
        self.msg = ""
        for i in range(4):
            if not self.btn_menu(i).collidepoint(pos):
                continue
            if i == 0:
                self.modo_pendente = "ia"
                self.fase = Tela.ESCOLHER_DECK
            elif i == 1:
                self.modo_pendente = "pvp"
                self.fase = Tela.ESCOLHER_DECK
            elif i == 2:
                self.confirmar_sobrescrever = None
                self.editando_nome = False
                self.fase = Tela.DECK
            else:
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    def clique_escolher_deck(self, pos):
        validos, linhas, r_criar, r_editar, r_voltar = self._rects_escolher_deck()
        if r_voltar.collidepoint(pos):
            self.fase = Tela.MENU
            return
        if not validos:
            if r_criar.collidepoint(pos):
                self.confirmar_sobrescrever = None
                self.editando_nome = False
                self.deck_msg = ""
                self.fase = Tela.DECK
            return
        if r_editar.collidepoint(pos):
            self.confirmar_sobrescrever = None
            self.editando_nome = False
            self.deck_msg = ""
            self.fase = Tela.DECK
            return
        for r, (nome, d) in zip(linhas, validos):
            if r.collidepoint(pos):
                self.deck = dict(d)
                self.deck_nome = nome
                self.deck_carregado = nome
                salvar_deck(self.deck)
                if self.modo_pendente == "ia":
                    self.iniciar_ia()
                else:
                    self.fase = Tela.PVP
                return

    def clique_pvp(self, pos):
        R = lambda y: pygame.Rect(490, y, 300, 56)
        if self.fase == Tela.PVP:
            if R(250).collidepoint(pos):
                self.fechar_rede()
                self.rede = Rede()
                self.papel, self.hello, self.msg = 0, False, ""
                self.seed = random.randrange(1, 2**31)
                self.ip = ip_local()
                self.codigo = codificar(self.ip)
                self.rede.hospedar(PORTA)
                self.fase = Tela.HOST
                if self.rede.estado == "erro":
                    self.msg = self.rede.erro
                    self.fechar_rede()
                    self.fase = Tela.PVP
            elif R(330).collidepoint(pos):
                self.fase, self.entrada, self.msg = Tela.ENTRAR, "", ""
            elif R(410).collidepoint(pos):
                self.fase, self.msg = Tela.MENU, ""
        elif self.fase == Tela.HOST:
            if R(600).collidepoint(pos):
                self.fechar_rede()
                self.fase, self.msg = Tela.PVP, ""
        elif self.fase == Tela.ENTRAR:
            if R(380).collidepoint(pos):
                self.tentar_entrar()
            elif R(450).collidepoint(pos):
                self.fechar_rede()
                self.fase, self.msg = Tela.PVP, ""

    def tentar_entrar(self):
        if self.rede and self.rede.estado == "conectando":
            return
        try:
            host, porta = decodificar(self.entrada)
        except ValueError:
            self.msg = "Código inválido."
            return
        self.fechar_rede()
        self.rede = Rede()
        self.papel, self.hello = 1, False
        self.msg = f"Conectando em {host}..."
        self.rede.entrar(host, porta)

    def _slot_alvo_bloqueio(self, pos):
        """Retorna índice do atacante se pos está sobre um slot da Zona de Combate (op ou eu)."""
        n = len(self.atacantes)
        for i in range(n):
            if self._rect_slot_comb(self.op, n, i).collidepoint(pos) or self._rect_slot_comb(self.eu, n, i).collidepoint(pos):
                return i
        return None

    def clique_jogo(self, pos):
        if self.anim:
            if self.B1.collidepoint(pos):
                self.anim = None
            return
        if self.perdedor is not None:
            self.fase = Tela.MENU
            self.fechar_rede()
            return
        if self.res:
            if self.B1.collidepoint(pos):
                self.res = None
            return
        eu = self.eu
        if PEND:
            h = PEND[0]
            if h["j"] is not eu:
                return
            if h["t"] == Pendencia.SACRIFICIO:
                if self.B1.collidepoint(pos):
                    self.emitir({"k": Acao.SACRIFICAR, "i": -1})
                    return
                for i, u in enumerate(eu.mesa):
                    if u is not h["src"] and self.r_mesa(eu, i).collidepoint(pos):
                        self.emitir({"k": Acao.SACRIFICAR, "i": i})
                        return
            elif h["t"] == Pendencia.INVOCACAO:
                if self.B1.collidepoint(pos):
                    self.emitir({"k": Acao.SUBSTITUIR, "i": -1})
                    return
                for i in range(len(eu.mesa)):
                    if self.r_mesa(eu, i).collidepoint(pos):
                        self.emitir({"k": Acao.SUBSTITUIR, "i": i})
                        return
            else:
                for i in range(len(eu.mao)):
                    if self.r_mao(i).collidepoint(pos):
                        self.emitir({"k": Acao.DESCARTAR, "i": i})
                        return
            return
        att = self.J[self.vez]
        if self.sub == Etapa.PRINCIPAL and att is eu:
            for i, u in enumerate(eu.mao):
                if self.r_mao(i).collidepoint(pos):
                    e = erro_carta(eu, u)
                    if e:
                        log(e)
                    else:
                        self.emitir({"k": Acao.JOGAR, "i": i})
                    return
            for i, u in enumerate(eu.mesa):
                if self.r_mesa(eu, i).collidepoint(pos):
                    if att.atacou_turno:
                        log("Apenas um combate por turno é permitido.")
                    elif u.pode_atacar:
                        self.drag = {"u": u, "start": pos, "pos": pos, "ativo": False}
                    else:
                        log(f"{u.nome} ainda não pode atacar neste turno.")
                    return
            if self.B1.collidepoint(pos) and self.sel and not att.atacou_turno:
                self.emitir({"k": Acao.ATACAR, "l": [eu.mesa.index(u) for u in self.sel if u in eu.mesa]})
            elif self.B2.collidepoint(pos):
                self.emitir({"k": Acao.FIM})
        elif self.sub == Etapa.ROCK and att is eu:
            if self.B1.collidepoint(pos):
                self.emitir({"k": Acao.ROCK, "i": -1})
                return
            u_f = self.rock_pend[0] if self.rock_pend else None
            if u_f:
                for u in self._rock_eligiveis(u_f, self.op):
                    if self.r_mesa(self.op, self.op.mesa.index(u)).collidepoint(pos):
                        self.emitir({"k": Acao.ROCK, "i": self.op.mesa.index(u)})
                        return
        elif self.sub == Etapa.BLOQUEIO and att.oponente is eu:
            forcados_vals = set(self.forcados.values())
            for u in eu.mesa:
                if self.r_mesa(eu, eu.mesa.index(u)).collidepoint(pos):
                    if u in forcados_vals:
                        log(f"{u.nome} foi forçado a bloquear!")
                    elif not u.assustado:
                        self.bsel = u
                        self.drag_bloq = {"u": u, "start": pos, "pos": pos, "ativo": False}
                    else:
                        log(f"{u.nome} está com medo e não pode bloquear!")
                    return
            idx_slot = self._slot_alvo_bloqueio(pos)
            if idx_slot is not None and self.bsel:
                a = self.atacantes[idx_slot]
                if a in self.forcados:
                    log(f"{a.nome} já tem bloqueador forçado!")
                elif pode_bloquear(self.bsel, a):
                    self.bl_tmp = {k: v for k, v in self.bl_tmp.items() if v is not self.bsel or k in self.forcados}
                    self.bl_tmp[a] = self.bsel
                    self.bsel = None
                else:
                    log(f"{self.bsel.nome} não pode bloquear {a.nome} (Esquivo)!")
                return
            if self.B1.collidepoint(pos):
                self.emitir(
                    {
                        "k": Acao.BLOQUEAR,
                        "m": [
                            [self.atacantes.index(a), eu.mesa.index(b)]
                            for a, b in self.bl_tmp.items()
                            if a not in self.forcados
                        ],
                    }
                )
            elif self.B2.collidepoint(pos):
                self.bl_tmp, self.bsel = dict(self.forcados), None
        elif self.sub == Etapa.REVISAO and self.decisor() is eu:
            if self.B1.collidepoint(pos):
                self.emitir({"k": Acao.CONFIRMAR})
            elif self.B2.collidepoint(pos) and att.oponente is eu and self.podebl:
                self.emitir({"k": Acao.REFAZER})

    def mover_mouse(self, pos):
        if self.arrasta:
            self.set_vol((pos[0] - self.r_vol().x) / self.r_vol().w)
        if self.drag:
            self.drag["pos"] = pos
            dx, dy = pos[0] - self.drag["start"][0], pos[1] - self.drag["start"][1]
            if dx * dx + dy * dy > 36:
                self.drag["ativo"] = True
        if self.drag_bloq:
            self.drag_bloq["pos"] = pos
            dx, dy = pos[0] - self.drag_bloq["start"][0], pos[1] - self.drag_bloq["start"][1]
            if dx * dx + dy * dy > 36:
                self.drag_bloq["ativo"] = True

    def soltar_mouse(self, pos):
        self.arrasta = False
        if self.drag:
            d = self.drag
            self.drag = None
            u = d["u"]
            if u in self.eu.mesa and u.pode_atacar and not self.J[self.vez].atacou_turno:
                if d["ativo"]:
                    if pos[0] < 1005 and pos[1] <= self.R_COMB_EU.bottom + 8:
                        idx = self._idx_insercao_atq(pos[0], ignorar=u)
                        if u in self.sel:
                            self.sel.remove(u)
                        self.sel.insert(idx, u)
                    elif u in self.sel:
                        self.sel.remove(u)
                else:
                    if u in self.sel:
                        self.sel.remove(u)
                    else:
                        self.sel.append(u)
        if self.drag_bloq:
            d = self.drag_bloq
            self.drag_bloq = None
            u = d["u"]
            if (
                self.sub == Etapa.BLOQUEIO
                and self.J[self.vez].oponente is self.eu
                and u not in self.forcados.values()
            ):
                if d["ativo"]:
                    idx_slot = self._slot_alvo_bloqueio(pos)
                    if idx_slot is not None:
                        a = self.atacantes[idx_slot]
                        if a not in self.forcados and pode_bloquear(u, a):
                            self.bl_tmp = {
                                k: v for k, v in self.bl_tmp.items() if v is not u or k in self.forcados
                            }
                            self.bl_tmp[a] = u
                            self.bsel = None
                    elif pos[1] >= self.R_BANCO_EU.top - 4:
                        self.bl_tmp = {k: v for k, v in self.bl_tmp.items() if v is not u or k in self.forcados}
                elif any(v is u for k, v in self.bl_tmp.items() if k not in self.forcados):
                    # Clique simples num bloqueador já em frente ao atacante remove o bloqueio
                    self.bl_tmp = {k: v for k, v in self.bl_tmp.items() if v is not u or k in self.forcados}
                    self.bsel = None

    # ------------------------------------------------------------ EFEITOS & ANIMAÇÃO DE COMBATE
    def _pos_alvo_fx(self, obj, is_nexus=False):
        if is_nexus:
            return self.nexus_pos.get(id(obj), (280, 26 if obj is self.op else 545))
        return self.card_pos.get(id(obj), (500, 110 if obj.dono is self.op else 460))

    def _lancar_fx(self, ev):
        agora = pygame.time.get_ticks()
        p0 = self.card_pos.get(id(ev["src"]), (500, 460 if ev["src"].dono is self.eu else 110))
        if ev["t"] == "dano_u":
            p1 = self._pos_alvo_fx(ev["dst"], False)
            cor = (255, 110, 50)
        else:
            p1 = self._pos_alvo_fx(ev["alvo_j"], True)
            cor = (255, 70, 95)
        self.fx.append({"p0": p0, "p1": p1, "n": ev["n"], "t0": agora, "dur": 620, "cor": cor})

    def flush_fx(self):
        if not FX_EVENTOS:
            return
        while FX_EVENTOS:
            self._lancar_fx(FX_EVENTOS.pop(0))

    def desenhar_fx(self):
        if not self.fx:
            return
        agora = pygame.time.get_ticks()
        T = self.tela
        vivos = []
        for f in self.fx:
            prog = (agora - f["t0"]) / f["dur"]
            if prog >= 1.0:
                continue
            vivos.append(f)
            x0, y0 = f["p0"]
            x1, y1 = f["p1"]
            if prog < 0.38:
                u = prog / 0.38
                px, py = int(x0 + (x1 - x0) * u), int(y0 + (y1 - y0) * u)
                pygame.draw.line(T, f["cor"], (x0, y0), (px, py), 4)
                pygame.draw.circle(T, (255, 240, 180), (px, py), 9)
                pygame.draw.circle(T, f["cor"], (px, py), 14, 2)
            else:
                u = (prog - 0.38) / 0.62
                rad = int(12 + 34 * u)
                pygame.draw.circle(T, f["cor"], (int(x1), int(y1)), rad, 3)
                if u < 0.45:
                    s_ov = pygame.Surface((96, 96), pygame.SRCALPHA)
                    pygame.draw.circle(s_ov, (*f["cor"], int(150 * (1 - u / 0.45))), (48, 48), 44)
                    T.blit(s_ov, (int(x1) - 48, int(y1) - 48))
                self.txt(f"-{f['n']}", 26, (255, 95, 95), (int(x1), int(y1 - 12 - 26 * u)), True, True)
        self.fx = vivos

    def _atualizar_anim(self):
        if not self.anim:
            return None
        agora = pygame.time.get_ticks()
        idx = self.anim["idx"]
        passos = self.anim["passos"]
        while idx < len(passos) and agora - self.anim["t0"] >= self.anim["dur"]:
            self.anim["t0"] += self.anim["dur"]
            idx += 1
            self.anim["idx"] = idx
        if idx >= len(passos):
            self.anim = None
            return None
        prog = (agora - self.anim["t0"]) / self.anim["dur"]
        passo = passos[idx]
        if prog >= 0.45 and idx not in self.anim["fx_feito"]:
            self.anim["fx_feito"].add(idx)
            for ev in passo["fx"]:
                self._lancar_fx(ev)
        return passo, prog

    def morto(self, r):
        ov = pygame.Surface(r.size, pygame.SRCALPHA)
        ov.fill((10, 6, 12, 175))
        self.tela.blit(ov, r.topleft)
        self.txt("CAIU", 18, (235, 75, 75), r.center, True, True)

    # ------------------------------------------------------------ TELAS (Menu, PvP, Editor)
    def tela_menu(self):
        self.txt("ORDEM DO FLUXO", 56, (235, 195, 85), (640, 102), True, True)
        self.txt("Jogo de Cartas Tático", 18, (150, 145, 180), (640, 146), True)
        validos = self._decks_validos()
        info = (
            f"Decks salvos prontos: {len(validos)}"
            if validos
            else f"Nenhum deck salvo pronto — crie um em {BOTAO_DECK}"
        )
        self.txt(
            info,
            19,
            (120, 225, 145) if validos else (240, 170, 80),
            (640, 192),
            True,
        )
        for i, t in enumerate(("JOGAR CONTRA A IA", "JOGAR PVP (SALA)", BOTAO_DECK, "SAIR")):
            self.botao(self.btn_menu(i), t, sz=21)
        if self.msg:
            for k, linha in enumerate(self.quebra(self.f(18), self.msg, 760)):
                self.txt(linha, 18, (240, 140, 120), (640, 600 + k * 24), True)

    def tela_escolher_deck(self):
        T = self.tela
        modo_txt = "Partida contra a IA" if self.modo_pendente == "ia" else "Partida PvP (Sala)"
        self.txt("ESCOLHER DECK", 40, (235, 195, 85), (640, 62), True, True)
        self.txt(modo_txt, 18, (150, 145, 185), (640, 104), True)
        validos, linhas, r_criar, r_editar, r_voltar = self._rects_escolher_deck()
        if not validos:
            box = pygame.Rect(310, 196, 660, 236)
            pygame.draw.rect(T, (28, 24, 42), box, border_radius=12)
            pygame.draw.rect(T, (110, 95, 150), box, 2, border_radius=12)
            self.txt("Você ainda não tem um deck salvo completo.", 22, (240, 185, 110), (640, 250), True)
            self.txt(
                f"Monte e salve pelo menos 1 deck com {TAM_DECK} cartas para jogar.",
                17,
                (190, 185, 210),
                (640, 294),
                True,
            )
            self.botao(r_criar, "FAZER UM DECK", sz=20, col_at=(70, 130, 75))
            self.botao(r_voltar, "VOLTAR", sz=18)
            return
        mx, my = pygame.mouse.get_pos()
        for r, (nome, d) in zip(linhas, validos):
            hv = r.collidepoint((mx, my))
            ativo = nome == self.deck_carregado
            bg = (52, 46, 78) if hv else ((38, 34, 58) if ativo else (28, 24, 42))
            bd = (235, 195, 85) if hv else ((130, 185, 240) if ativo else (88, 76, 122))
            pygame.draw.rect(T, bg, r, border_radius=10)
            pygame.draw.rect(T, bd, r, 2, border_radius=10)
            herois = [self.modelos[i].nome for i in sorted(d) if i in self.modelos and self.modelos[i].heroi]
            resumo = f"Heróis: {', '.join(herois)}" if herois else "Sem heróis"
            self.txt(nome, 21, (245, 225, 145) if ativo else (238, 238, 248), (r.x + 18, r.y + 8), False, True)
            self.txt(resumo, 14, (175, 175, 200), (r.x + 18, r.y + 33))
            pill = pygame.Rect(r.right - 122, r.y + 12, 104, 32)
            self.botao(pill, "JOGAR", sz=15, col_at=(70, 130, 75))
        self.botao(r_editar, "CRIAR / EDITAR DECK", sz=18, col_at=(65, 95, 145))
        self.botao(r_voltar, "VOLTAR", sz=18)

    def tela_pvp(self):
        R = lambda y: pygame.Rect(490, y, 300, 56)
        if self.fase == Tela.PVP:
            self.txt("JOGO ONLINE (PVP)", 44, (230, 190, 80), (640, 120), True, True)
            self.txt(
                "Um jogador cria a sala e passa o código; o outro entra com ele.",
                20,
                (200, 200, 210),
                (640, 190),
                True,
            )
            for y, t in ((250, "CRIAR SALA"), (330, "ENTRAR EM SALA"), (410, "VOLTAR")):
                self.botao(R(y), t, sz=22)
        elif self.fase == Tela.HOST:
            self.txt("SALA CRIADA", 40, (230, 190, 80), (640, 100), True, True)
            self.txt("Passe este código ao outro jogador:", 22, (200, 200, 210), (640, 180), True)
            self.txt(self.codigo, 80, (120, 220, 140), (640, 260), True, True)
            self.txt(f"(ou IP direto: {self.ip}:{PORTA})", 18, (160, 160, 175), (640, 330), True)
            self.txt(
                "Aguardando o oponente conectar" + "." * (pygame.time.get_ticks() // 400 % 4),
                22,
                (230, 190, 80),
                (640, 400),
                True,
            )
            for k, linha in enumerate(
                self.quebra(
                    self.f(16),
                    f"Mesma rede (Wi-Fi/LAN): o código basta. Pela internet: libere a porta {PORTA} (TCP) no roteador e passe seu IP público "
                    "como IP:porta, ou use uma VPN como ZeroTier/Radmin/Hamachi e passe o IP dela.",
                    760,
                )
            ):
                self.txt(linha, 16, (150, 150, 165), (640, 470 + k * 22), True)
            self.botao(R(600), "CANCELAR", sz=22)
        else:
            self.txt("ENTRAR EM UMA SALA", 40, (230, 190, 80), (640, 110), True, True)
            self.txt(
                "Digite o código da sala (ou IP:porta) e pressione ENTER",
                20,
                (200, 200, 210),
                (640, 200),
                True,
            )
            box = pygame.Rect(440, 250, 400, 60)
            pygame.draw.rect(self.tela, (40, 36, 52), box, border_radius=8)
            pygame.draw.rect(self.tela, (150, 110, 30), box, 2, border_radius=8)
            self.txt(
                self.entrada + ("|" if pygame.time.get_ticks() // 500 % 2 else ""),
                34,
                (255, 255, 255),
                box.center,
                True,
                True,
            )
            self.botao(R(380), "ENTRAR", bool(self.entrada), 22)
            self.botao(R(450), "VOLTAR", sz=22)
        if self.msg and self.fase != Tela.HOST:
            for k, linha in enumerate(self.quebra(self.f(18), self.msg, 760)):
                self.txt(linha, 18, (240, 140, 120), (640, 540 + k * 24), True)

    # --- editor de deck
    def r_col(self, i):
        return pygame.Rect(20 + (i % 9) * 98, 80 + (i // 9) * 136, 92, 128)

    def lista_deck(self):
        return sorted((i for i, n in self.deck.items() if n > 0), key=lambda i: (self.modelos[i].custo, i))

    def pode_add(self, i):
        return (
            self.deck.get(i, 0) < lim_carta(i)
            and sum(self.deck.values()) < TAM_DECK
            and not (EH_HEROI[i] and n_herois(self.deck) >= MAX_HEROIS)
        )

    def add_carta(self, i):
        if self.pode_add(i):
            self.deck[i] = self.deck.get(i, 0) + 1

    def rem_carta(self, i):
        if self.deck.get(i, 0) > 0:
            self.deck[i] -= 1
            if not self.deck[i]:
                del self.deck[i]

    def _proximo_nome_deck(self, base=None):
        limpo = (base or "").strip() or NOME_DECK_PADRAO
        n = 1 if base is None else 2
        if base is None and limpo not in self.decks_salvos:
            return limpo
        while True:
            suf = f" {n}" if base is None else f" ({n})"
            cand = f"{limpo[: MAX_NOME_DECK - len(suf)]}{suf}"
            if cand not in self.decks_salvos:
                return cand
            n += 1

    def _rects_confirmacao_deck(self):
        return (
            pygame.Rect(590, 648, 142, 34),
            pygame.Rect(742, 648, 148, 34),
            pygame.Rect(590, 690, 300, 32),
        )

    def _salvar_deck_atual(self, forcar=False, como_copia=False):
        n = sum(self.deck.values())
        if n != TAM_DECK:
            self.confirmar_sobrescrever = None
            self.deck_msg = f"Precisa de exatamente {TAM_DECK} cartas ({n}/{TAM_DECK})."
            return False
        nome = (self.deck_nome or "").strip() or self._proximo_nome_deck()
        if como_copia:
            nome = self._proximo_nome_deck(nome)
        elif not forcar and nome in self.decks_salvos and self.decks_salvos[nome] != self.deck:
            self.confirmar_sobrescrever = nome
            self.editando_nome = False
            self.deck_msg = f"'{nome}' já existe com outras cartas. Confirme."
            return False
        if nome not in self.decks_salvos and len(self.decks_salvos) >= MAX_DECKS_SALVOS:
            self.confirmar_sobrescrever = None
            self.deck_msg = f"Limite de {MAX_DECKS_SALVOS} decks: remova um antes."
            return False
        self.deck_nome = nome
        self.decks_salvos[nome] = dict(self.deck)
        salvar_decks_salvos(self.decks_salvos)
        salvar_deck(self.deck)
        self.deck_carregado = nome
        self.confirmar_sobrescrever = None
        self.editando_nome = False
        self.deck_msg = f"Deck '{nome}' salvo!"
        return True

    def clique_deck(self, pos, botao):
        self.editando_nome = False
        if self.confirmar_sobrescrever:
            r_over, r_copy, r_canc = self._rects_confirmacao_deck()
            if r_over.collidepoint(pos):
                self._salvar_deck_atual(forcar=True)
                return
            if r_copy.collidepoint(pos):
                self._salvar_deck_atual(como_copia=True)
                return
            if r_canc.collidepoint(pos):
                self.confirmar_sobrescrever = None
                self.deck_msg = "Salvamento cancelado."
                return
        if pygame.Rect(590, 532, 212, 30).collidepoint(pos):
            self.confirmar_sobrescrever = None
            self.editando_nome = True
            return
        if pygame.Rect(810, 532, 80, 30).collidepoint(pos):
            self._salvar_deck_atual()
            return
        for k, nome in enumerate(sorted(self.decks_salvos)[:MAX_DECKS_SALVOS]):
            y = 568 + k * 23
            if pygame.Rect(862, y, 28, 21).collidepoint(pos):
                del self.decks_salvos[nome]
                salvar_decks_salvos(self.decks_salvos)
                if self.deck_carregado == nome:
                    self.deck_carregado = None
                self.confirmar_sobrescrever = None
                self.deck_msg = f"Deck '{nome}' removido."
                return
            if pygame.Rect(590, y, 268, 21).collidepoint(pos):
                self.deck = dict(self.decks_salvos[nome])
                self.deck_nome = nome
                self.deck_carregado = nome
                self.confirmar_sobrescrever = None
                salvar_deck(self.deck)
                self.deck_msg = f"Deck '{nome}' carregado!"
                return
        for n, i in enumerate(ORDEM):
            if self.r_col(n).collidepoint(pos):
                self.confirmar_sobrescrever = None
                self.add_carta(i) if botao == 1 else self.rem_carta(i)
                self.deck_msg = ""
                return
        for k, i in enumerate(self.lista_deck()):
            if pygame.Rect(925, 112 + k * 24, 340, 22).collidepoint(pos):
                self.confirmar_sobrescrever = None
                self.rem_carta(i)
                self.deck_msg = ""
                return
        if pygame.Rect(915, 650, 82, 42).collidepoint(pos):
            self.confirmar_sobrescrever = None
            self.deck = {}
            self.deck_carregado = None
            self.deck_nome = self._proximo_nome_deck()
            self.editando_nome = True
            self.deck_msg = "Novo deck criado! Monte 20 cartas e salve."
        elif pygame.Rect(1004, 650, 82, 42).collidepoint(pos):
            self.confirmar_sobrescrever = None
            self.deck = {}
            self.deck_msg = "Lista atual limpa."
        elif pygame.Rect(1093, 650, 90, 42).collidepoint(pos):
            self.confirmar_sobrescrever = None
            self.deck = deck_aleatorio()
            self.deck_msg = "Deck aleatório gerado. Clique em SALVAR para guardar."
        elif pygame.Rect(1190, 650, 80, 42).collidepoint(pos):
            self.confirmar_sobrescrever = None
            salvar_deck(self.deck)
            self.fase = Tela.MENU
            self.deck_msg = ""

    def tela_deck(self):
        n = sum(self.deck.values())
        mx, my = pygame.mouse.get_pos()
        hov = None
        self.txt("CRIAR DECK", 34, (230, 190, 80), (20, 18), b=True)
        self.txt(
            f"Clique esquerdo: adicionar  |  direito (ou clique na lista): remover  |  heróis: até {LIM_HEROI} cópias (máx. {MAX_HEROIS} no total), outros: até {LIM_LACAIO}",
            15,
            (170, 170, 185),
            (230, 30),
        )
        for k, i in enumerate(ORDEM):
            r = self.r_col(k)
            c = self.deck.get(i, 0)
            cheio = not self.pode_add(i)
            self.carta(self.modelos[i], r, (90, 230, 120) if c else None)
            if cheio and not c:
                ov = pygame.Surface(r.size, pygame.SRCALPHA)
                ov.fill((0, 0, 0, 120))
                self.tela.blit(ov, r.topleft)
            if c:
                pygame.draw.circle(self.tela, (20, 120, 50), (r.right - 14, r.y + 14), 13)
                self.txt(f"x{c}", 14, (255, 255, 255), (r.right - 14, r.y + 14), True, True)
            if r.collidepoint(mx, my):
                hov = i
        sd_box = pygame.Rect(580, 502, 320, 234)
        pygame.draw.rect(self.tela, (24, 20, 34), sd_box, border_radius=8)
        pygame.draw.rect(self.tela, (70, 58, 98), sd_box, 1, border_radius=8)
        if self.deck_carregado and self.deck_carregado in self.decks_salvos:
            alterado = self.decks_salvos[self.deck_carregado] != self.deck
            st_lbl = f"EDITANDO: {self.deck_carregado[:15]}{' *' if alterado else ''}"
            st_cor = (245, 190, 95) if alterado else (130, 220, 155)
        else:
            st_lbl = "NOVO DECK (NÃO SALVO)"
            st_cor = (155, 190, 235)
        self.txt("DECKS SALVOS", 14, (230, 190, 80), (590, 509), b=True)
        self.txt(st_lbl, 12, st_cor, (702, 511))
        inp = pygame.Rect(590, 532, 212, 30)
        pygame.draw.rect(self.tela, (38, 34, 52), inp, border_radius=5)
        pygame.draw.rect(
            self.tela,
            (220, 180, 70) if self.editando_nome else (85, 75, 110),
            inp,
            2 if self.editando_nome else 1,
            border_radius=5,
        )
        cur = "|" if self.editando_nome and pygame.time.get_ticks() // 500 % 2 else ""
        self.txt(self.deck_nome + cur, 14, (245, 240, 250), (inp.x + 8, inp.y + 7))
        self.botao(pygame.Rect(810, 532, 80, 30), "SALVAR", n == TAM_DECK, 13, (45, 130, 75))
        if self.confirmar_sobrescrever:
            av = pygame.Rect(586, 568, 308, 162)
            pygame.draw.rect(self.tela, (44, 26, 36), av, border_radius=8)
            pygame.draw.rect(self.tela, (235, 165, 70), av, 2, border_radius=8)
            self.txt("EVITAR SOBRESCREVER DECK", 14, (245, 200, 100), (740, 582), True, True)
            av_t = f"Já existe '{self.confirmar_sobrescrever}' com outra lista."
            for q, ln in enumerate(self.quebra(self.f(13), av_t, 286)[:2]):
                self.txt(ln, 13, (238, 228, 238), (740, 606 + q * 18), True)
            r_over, r_copy, r_canc = self._rects_confirmacao_deck()
            self.botao(r_over, "SOBRESCREVER", sz=13, col_at=(175, 70, 65))
            self.botao(r_copy, "SALVAR CÓPIA", sz=13, col_at=(55, 130, 80))
            self.botao(r_canc, "CANCELAR", sz=13, col_at=(70, 65, 95))
        else:
            nomes_s = sorted(self.decks_salvos)[:MAX_DECKS_SALVOS]
            if not nomes_s:
                self.txt("Nenhum deck salvo ainda.", 13, (140, 140, 160), (594, 582))
            for k, nome in enumerate(nomes_s):
                y = 568 + k * 23
                rr = pygame.Rect(590, y, 268, 21)
                ativo = nome == self.deck_carregado
                pygame.draw.rect(
                    self.tela,
                    (55, 48, 82) if (rr.collidepoint(mx, my) or ativo) else (32, 28, 46),
                    rr,
                    border_radius=4,
                )
                if ativo:
                    pygame.draw.rect(self.tela, (220, 185, 80), rr, 1, border_radius=4)
                self.txt(nome[:18], 13, (235, 210, 120) if ativo else (220, 220, 235), (596, y + 3))
                self.txt(f"{sum(self.decks_salvos[nome].values())}/{TAM_DECK}", 12, (140, 205, 165), (815, y + 3))
                xr = pygame.Rect(862, y, 28, 21)
                pygame.draw.rect(
                    self.tela, (130, 45, 55) if xr.collidepoint(mx, my) else (70, 35, 45), xr, border_radius=4
                )
                self.txt("X", 12, (255, 220, 220), xr.center, True, True)
        pygame.draw.rect(self.tela, (26, 22, 36), (915, 50, 355, 590), border_radius=8)
        self.txt(
            f"SEU DECK  {n}/{TAM_DECK}",
            24,
            (120, 220, 140) if n == TAM_DECK else (240, 170, 80),
            (925, 58),
            b=True,
        )
        for k, i in enumerate(self.lista_deck()):
            m = self.modelos[i]
            r = pygame.Rect(925, 112 + k * 24, 340, 22)
            if r.collidepoint(mx, my):
                hov = i
                pygame.draw.rect(self.tela, (60, 50, 80), r, border_radius=4)
            self.txt(
                f"{self.deck[i]}x  {m.nome}",
                16,
                (230, 200, 90) if m.heroi else (225, 225, 235),
                (932, 114 + k * 24),
            )
            stat = f"custo {m.custo}" if isinstance(m, Feitico) else f"{m.custo}  {m.atk}/{m.hp}"
            self.txt(stat, 16, (150, 200, 255), (1205, 114 + k * 24))
        for x, w_b, t, c_b in (
            (915, 82, "NOVO", (55, 105, 160)),
            (1004, 82, "LIMPAR", (150, 110, 30)),
            (1093, 90, "ALEATÓRIO", (150, 110, 30)),
            (1190, 80, "VOLTAR", (150, 110, 30)),
        ):
            self.botao(pygame.Rect(x, 650, w_b, 42), t, True, 13, c_b)
        self.txt(f"Heróis: {n_herois(self.deck)}/{MAX_HEROIS}", 15, (230, 200, 90), (925, 620))
        if self.deck_msg:
            cor_m = (
                (120, 230, 150)
                if ("salvo" in self.deck_msg or "carregado" in self.deck_msg)
                else (245, 175, 100)
            )
            self.txt(self.deck_msg[:44], 14, cor_m, (925, 704))
        elif n != TAM_DECK:
            self.txt(f"Faltam {TAM_DECK - n} cartas para poder jogar.", 15, (240, 170, 80), (925, 704))
        if hov:
            m = self.modelos[hov]
            stats_t = f"custo {m.custo}" if isinstance(m, Feitico) else f"custo {m.custo}, {m.atk}/{m.hp}"
            self.txt(
                f"{m.nome} - {m.classe}   ({stats_t})   no deck: {self.deck.get(hov, 0)}/{lim_carta(hov)}",
                18,
                (230, 190, 80),
                (20, 508),
                b=True,
            )
            ls = self.quebra(self.f(16), m.desc, 545) + [f"{k}: {KWD[k]}" for k in sorted(m.kw)]
            for q, linha in enumerate(ls[:7]):
                self.txt(linha, 16, (220, 220, 230), (20, 538 + q * 22))

    # --- jogo & HUD
    def aviso(self):
        eu = self.eu
        if self.anim:
            return "Combate acontecendo da esquerda para a direita..."
        if self.res:
            return "Combate finalizado! Clique em CONTINUAR."
        if PEND:
            h = PEND[0]
            if h["j"] is not eu:
                return "Aguardando o oponente decidir..."
            if h["t"] == Pendencia.SACRIFICIO:
                return f"{h['src'].nome}: clique em um aliado para sacrificar e reerguer (ou NÃO SACRIFICAR)."
            if h["t"] == Pendencia.INVOCACAO:
                return f"Mesa cheia! Clique em uma unidade sua para substituí-la por {h['u'].nome}."
            return f"Mão cheia (máx. {MAX_MAO})! Clique em uma carta da mão para descartá-la."
        att = self.J[self.vez]
        if self.sub == Etapa.PRINCIPAL:
            if att is not eu:
                return "Vez do oponente..."
            return (
                "Combate já usado neste turno. Jogue cartas ou finalize."
                if att.atacou_turno
                else "Arraste unidades para Sua Zona de Combate!"
            )
        if self.sub == Etapa.ROCK:
            if att is eu and self.rock_pend:
                u_f = self.rock_pend[0]
                return f"Escolha um inimigo debilitado para bloquear {u_f.nome} (ou pule)."
            return "Oponente escolhendo bloqueador forçado..."
        if self.sub == Etapa.BLOQUEIO:
            return (
                "Arraste seus defensores para frente dos atacantes!"
                if att.oponente is eu
                else "O oponente está posicionando os bloqueadores..."
            )
        return "Revise o combate e clique em CONFIRMAR COMBATE." if self.decisor() is eu else "Aguardando confirmação do oponente..."

    def borda(self, u, w):
        eu = self.eu
        att = self.J[self.vez]
        if PEND:
            h = PEND[0]
            if h["j"] is eu and (
                (w == "eu" and h["t"] == Pendencia.INVOCACAO)
                or (w == "eu" and h["t"] == Pendencia.SACRIFICIO and u is not h["src"])
                or (w == "mao" and h["t"] == Pendencia.DESCARTE)
            ):
                return (230, 80, 80)
            return None
        if self.sub == Etapa.PRINCIPAL and att is eu and not self.atacantes and not self.res:
            if w == "eu" and u in self.sel:
                return (255, 155, 45)
            if w == "eu" and u.pode_atacar and not att.atacou_turno:
                return (90, 205, 115)
            if w == "mao" and u.eh_feitico(eu):
                return (200, 115, 250) if not erro_carta(eu, u) else (120, 70, 155)
            if w == "mao" and not erro_carta(eu, u):
                return (90, 230, 120)
        elif self.sub == Etapa.ROCK and att is eu:
            u_f = self.rock_pend[0] if self.rock_pend else None
            if w == "eu" and u is u_f:
                return (200, 110, 255)
            if w == "op" and u_f and u in self._rock_eligiveis(u_f, self.op):
                return (200, 110, 255)
        elif self.sub == Etapa.BLOQUEIO:
            if w == "eu" and u is self.bsel:
                return (80, 175, 255)
            if w == "eu" and u in self.forcados.values():
                return (200, 110, 255)
            if w == "eu" and u in self.bl_tmp.values():
                return (80, 165, 255)
            if w == "op" and u in self.forcados:
                return (200, 110, 255)
            if w == "op" and u in self.atacantes:
                return (240, 125, 50)
        elif self.sub == Etapa.REVISAO or self.anim or self.res:
            j_atq, atq, bl = self._comb_pares()
            if u in atq:
                return (245, 135, 45)
            if u in bl.values():
                return (80, 165, 255)
        return None

    def _hud_nexus(self, j, nx_val, x, y, base_cor):
        T = self.tela
        box = pygame.Rect(x, y, 168, 34)
        pct = max(0.0, min(1.0, nx_val / NEXUS))
        cor = base_cor if pct > 0.5 else ((235, 170, 55) if pct > 0.25 else (235, 70, 75))
        pygame.draw.rect(T, (18, 16, 30), box, border_radius=8)
        pygame.draw.rect(T, cor, box, 2, border_radius=8)
        self.nexus_pos[id(j)] = (box.x + 20, box.centery)
        pts = [(box.x + 19, box.y + 5), (box.x + 29, box.centery), (box.x + 19, box.bottom - 5), (box.x + 9, box.centery)]
        pygame.draw.polygon(T, cor, pts)
        pygame.draw.polygon(T, (255, 255, 255), pts, 1)
        self.txt("FLUXO", 10, (200, 200, 222), (box.x + 36, box.y + 3), b=True)
        self.txt(f"{max(0, nx_val)}/{NEXUS}", 14, (255, 255, 255), (box.right - 28, box.y + 10), True, True)
        bar = pygame.Rect(box.x + 36, box.bottom - 10, 122, 5)
        pygame.draw.rect(T, (42, 38, 56), bar, border_radius=3)
        if pct > 0:
            pygame.draw.rect(T, cor, (bar.x, bar.y, max(4, int(bar.w * pct)), bar.h), border_radius=3)

    def _hud_mana(self, j, x, y, completo=True):
        T = self.tela
        max_m = min(MAX_MANA, j.turnos)
        w = 216 if completo else 142
        box = pygame.Rect(x, y, w, 34)
        pygame.draw.rect(T, (18, 20, 36), box, border_radius=8)
        pygame.draw.rect(T, (60, 120, 225), box, 1, border_radius=8)
        pygame.draw.circle(T, (45, 115, 240), (box.x + 16, box.centery), 9)
        pygame.draw.circle(T, (175, 225, 255), (box.x + 16, box.centery), 9, 1)
        self.txt(
            f"{j.mana}/{max_m}",
            13,
            (255, 255, 255),
            (box.x + 48, box.y + 10 if completo else box.centery),
            True,
            True,
        )
        if completo:
            self.txt("MANA", 9, (150, 205, 255), (box.x + 92, box.y + 3), b=True)
            for k in range(MAX_MANA):
                cx, cy = box.x + 35 + k * 17, box.bottom - 9
                col = (70, 180, 255) if k < j.mana else ((35, 65, 120) if k < max_m else (40, 38, 52))
                pygame.draw.circle(T, col, (cx, cy), 5)
                if k < max_m:
                    pygame.draw.circle(T, (175, 225, 255), (cx, cy), 5, 1)
        else:
            self.txt("MANA", 10, (150, 205, 255), (box.x + 104, box.y + 4), True, True)
            for k in range(MAX_MANA):
                cx, cy = box.x + 76 + k * 6, box.bottom - 9
                col = (70, 180, 255) if k < j.mana else ((35, 65, 120) if k < max_m else (45, 42, 58))
                pygame.draw.circle(T, col, (cx, cy), 2)

    def _hud_cartas_op(self, op, x, y):
        T = self.tela
        n = len(op.mao)
        box = pygame.Rect(x, y, 252, 36)
        pygame.draw.rect(T, (22, 18, 34), box, border_radius=8)
        pygame.draw.rect(T, (95, 72, 130), box, 1, border_radius=8)
        self.txt(f"Mão: {n}/{MAX_MAO}", 13, (235, 210, 160), (box.x + 10, box.y + 10), b=True)
        cw, ch = 20, 26
        step = min(22, max(12, 130 // max(1, n)))
        x0 = box.x + 92
        for i in range(n):
            cr = pygame.Rect(x0 + i * step, box.y + 5, cw, ch)
            pygame.draw.rect(T, (60, 44, 90), cr, border_radius=3)
            pygame.draw.rect(T, (188, 148, 72), cr, 1, border_radius=3)
            pygame.draw.polygon(
                T,
                (135, 98, 185),
                [(cr.centerx, cr.y + 5), (cr.right - 4, cr.centery), (cr.centerx, cr.bottom - 5), (cr.x + 4, cr.centery)],
            )

    def _desenhar_hud(self, sn_anim):
        T = self.tela
        e, p = self.op, self.eu
        att = self.J[self.vez]
        nx_e = sn_anim[id(e)] if sn_anim else e.nexus
        nx_p = sn_anim[id(p)] if sn_anim else p.nexus
        # Barra superior (Oponente)
        top_r = pygame.Rect(16, 4, 976, 44)
        pygame.draw.rect(T, (28, 22, 42), top_r, border_radius=10)
        pygame.draw.rect(T, (220, 95, 95) if att is e else (75, 60, 105), top_r, 2 if att is e else 1, border_radius=10)
        self.txt(e.nome, 16, (245, 165, 165), (26, 9), b=True)
        self.txt("TURNO DELE" if att is e else "Aguardando", 10, (230, 120, 120) if att is e else (130, 125, 150), (26, 29))
        self._hud_nexus(e, nx_e, 168, 9, (225, 78, 90))
        self._hud_mana(e, 344, 9, completo=False)
        for lbl, val, px in (("Deck", len(e.deck), 494), ("Cem.", len(e.cemit), 604)):
            pr = pygame.Rect(px, 9, 102, 34)
            pygame.draw.rect(T, (20, 17, 32), pr, border_radius=8)
            pygame.draw.rect(T, (75, 65, 98), pr, 1, border_radius=8)
            self.txt(f"{lbl}: {val}", 13, (205, 200, 225), pr.center, True, True)
        self._hud_cartas_op(e, 730, 8)
        # Barra inferior (Jogador)
        bot_r = pygame.Rect(16, 524, 976, 46)
        pygame.draw.rect(T, (20, 25, 42), bot_r, border_radius=10)
        pygame.draw.rect(T, (95, 205, 245) if att is p else (70, 62, 100), bot_r, 2 if att is p else 1, border_radius=10)
        self.txt(p.nome, 16, (145, 215, 255), (26, 530), b=True)
        self.txt("SEU TURNO" if att is p else "Em espera", 10, (110, 235, 165) if att is p else (130, 135, 160), (26, 550))
        self._hud_nexus(p, nx_p, 136, 530, (65, 200, 145))
        self._hud_mana(p, 312, 530, completo=True)
        for lbl, val, px in (("Deck", len(p.deck), 536), ("Cem.", len(p.cemit), 620)):
            pr = pygame.Rect(px, 530, 78, 34)
            pygame.draw.rect(T, (18, 21, 36), pr, border_radius=8)
            pygame.draw.rect(T, (70, 82, 115), pr, 1, border_radius=8)
            self.txt(f"{lbl} {val}", 12, (200, 210, 235), pr.center, True, True)
        for k, linha in enumerate(self.quebra(self.f(13), self.aviso(), 274)[:2]):
            self.txt(linha, 13, (255, 212, 132), (708, 530 + k * 17), b=True)

    def _desenhar_zonas_tabuleiro(self):
        T = self.tela
        att = self.J[self.vez]
        p = self.eu
        # Fundo sutil do playmat
        pygame.draw.rect(T, (16, 14, 24), (0, 0, 1008, 760))
        # Zona 1: Banco do Oponente
        pygame.draw.rect(T, (24, 19, 34), self.R_BANCO_OP, border_radius=10)
        pygame.draw.rect(T, (56, 46, 76), self.R_BANCO_OP, 1, border_radius=10)
        self.txt("BANCO DO OPONENTE", 9.5, (132, 118, 152), (self.R_BANCO_OP.x + 10, self.R_BANCO_OP.y + 5), b=True)
        # Zona 2: Zona de Combate do Oponente
        comb_op_at = self._em_combate_ativo()
        cor_op = (190, 75, 85) if (comb_op_at and att is self.op) else ((75, 135, 200) if comb_op_at else (58, 48, 78))
        pygame.draw.rect(T, (32, 21, 35) if (comb_op_at and att is self.op) else (22, 19, 31), self.R_COMB_OP, border_radius=10)
        pygame.draw.rect(T, cor_op, self.R_COMB_OP, 2 if comb_op_at else 1, border_radius=10)
        self.txt("ZONA DE COMBATE DO OPONENTE", 9.5, cor_op if comb_op_at else (115, 105, 135), (self.R_COMB_OP.x + 10, self.R_COMB_OP.y + 5), b=True)
        # Linha de frente entre as duas zonas de combate
        div_col = (235, 170, 65) if (comb_op_at or self.sel) else (62, 52, 84)
        pygame.draw.line(T, div_col, (26, 284), (982, 284), 2 if (comb_op_at or self.sel) else 1)
        # Zona 3: Minha Zona de Combate
        minha_at = (self.sub == Etapa.PRINCIPAL and att is p and (self.sel or (self.drag and self.drag["ativo"]))) or comb_op_at
        cor_eu = (225, 145, 45) if (att is p and (self.sel or self.atacantes or (self.drag and self.drag["ativo"]))) else ((75, 160, 240) if comb_op_at else (58, 66, 98))
        pygame.draw.rect(T, (30, 24, 38) if minha_at else (20, 21, 33), self.R_COMB_EU, border_radius=10)
        pygame.draw.rect(T, cor_eu, self.R_COMB_EU, 2 if minha_at else 1, border_radius=10)
        self.txt("MINHA ZONA DE COMBATE", 9.5, cor_eu if minha_at else (115, 130, 165), (self.R_COMB_EU.x + 10, self.R_COMB_EU.y + 5), b=True)
        # Zona 4: Meu Banco
        pygame.draw.rect(T, (20, 23, 36), self.R_BANCO_EU, border_radius=10)
        pygame.draw.rect(T, (56, 66, 96), self.R_BANCO_EU, 1, border_radius=10)
        self.txt(f"MEU BANCO  ({len(p.mesa)}/{MAX_MESA} unidades)", 9.5, (135, 155, 192), (self.R_BANCO_EU.x + 10, self.R_BANCO_EU.y + 5), b=True)
        if self.sub == Etapa.PRINCIPAL and att is p and not self.atacantes and not self.res:
            if att.atacou_turno:
                self.txt("Combate já realizado neste turno", 13, (135, 130, 155), self.R_COMB_EU.center, True)
            elif not self.sel and not (self.drag and self.drag["ativo"]):
                self.txt(
                    "Arraste unidades aqui para atacar (esquerda -> direita)",
                    13,
                    (175, 150, 115),
                    self.R_COMB_EU.center,
                    True,
                )
            elif len(self.sel) > 1:
                self.txt("Ordem: Esquerda -> Direita", 10, (220, 175, 95), (self.R_COMB_EU.right - 145, self.R_COMB_EU.y + 6))

    def _desenhar_slots_combate(self, drag_u):
        """Desenha os slots alinhados frente a frente nas duas zonas de combate."""
        T = self.tela
        j_atq, atq, bl = self._comb_pares()
        n = len(atq)
        if not n:
            return
        j_def = j_atq.oponente
        mx, my = pygame.mouse.get_pos()
        for i, a in enumerate(atq):
            ra = self._rect_slot_comb(j_atq, n, i)
            rb = self._rect_slot_comb(j_def, n, i)
            b = bl.get(a)
            if not b:
                cor_slot = (95, 85, 115)
                lbl = "SEM BLOQ."
                if self.sub == Etapa.BLOQUEIO and j_def is self.eu:
                    cand = drag_u or self.bsel
                    hov = rb.collidepoint(mx, my) or ra.collidepoint(mx, my)
                    if cand and hov:
                        ok = a not in self.forcados and pode_bloquear(cand, a)
                        cor_slot = (80, 210, 130) if ok else (220, 75, 85)
                        lbl = "SOLTE AQUI" if ok else "BLOQUEIO INVÁLIDO"
                    else:
                        cor_slot = (80, 145, 225)
                        lbl = "BLOQUEAR AQUI"
                pygame.draw.rect(T, (26, 24, 38), rb, border_radius=8)
                pygame.draw.rect(T, cor_slot, rb, 2, border_radius=8)
                self.txt(lbl, 10, cor_slot, rb.center, True, True)
            else:
                cor_l = (200, 110, 255) if a in self.forcados else (80, 175, 255)
                pygame.draw.line(T, cor_l, (ra.centerx, min(ra.bottom, rb.bottom) - 10), (ra.centerx, max(ra.top, rb.top) + 10), 4)
                pygame.draw.circle(T, cor_l, (ra.centerx, 284), 6)

    def _desenhar_animacao_golpe(self):
        T = self.tela
        j_atq, atq, bl = self._comb_pares()
        anim_info = self._atualizar_anim()
        if not anim_info:
            return None
        passo, prog = anim_info
        idx = self.anim["idx"]
        pos_hit = prog >= 0.45
        su = passo["su"] if pos_hit else (self.anim["passos"][idx - 1]["su"] if idx > 0 else self.anim["su0"])
        n = len(atq)
        lunge = (prog / 0.45) if not pos_hit else max(0.0, 1.0 - (prog - 0.45) / 0.40)
        dy_dir = -1 if j_atq is self.eu else 1
        for i, a in enumerate(atq):
            ra = self._rect_slot_comb(j_atq, n, i)
            rb = self._rect_slot_comb(j_atq.oponente, n, i)
            b = bl.get(a)
            ra_d, rb_d = ra.copy(), rb.copy()
            if passo["modo"] == "golpe" and passo["att"] is a:
                ra_d.y += int(dy_dir * 34 * lunge)
                if pos_hit and passo["alvo"] is b and b is not None and prog < 0.72:
                    rb_d.x += int(5 * ((int(prog * 60) % 2) * 2 - 1))
            elif passo["modo"] == "contra" and passo["att"] is b and passo["alvo"] is a:
                rb_d.y -= int(dy_dir * 34 * lunge)
                if pos_hit and prog < 0.72:
                    ra_d.x += int(5 * ((int(prog * 60) % 2) * 2 - 1))
            self.card_pos[id(a)] = ra_d.center
            if b:
                self.card_pos[id(b)] = rb_d.center
                self.carta(b, rb_d, (80, 165, 255), su.get(id(b)))
                if not su.get(id(b), {}).get("vivo", True):
                    self.morto(rb_d)
            self.carta(a, ra_d, (245, 135, 45), su.get(id(a)))
            if not su.get(id(a), {}).get("vivo", True):
                self.morto(ra_d)
        if prog >= 0.42:
            u_p = min(1.0, (prog - 0.42) / 0.58)
            alvo_u = passo["alvo"]
            if alvo_u is None:
                tx, ty = self.nexus_pos.get(id(passo["att"].inimigo), (280, 26 if passo["att"].dono is self.eu else 545))
            else:
                tx, ty = self.card_pos.get(id(alvo_u), (500, 284))
            pygame.draw.line(T, (255, 235, 135), (tx - 22, ty - 22), (tx + 22, ty + 22), 4)
            pygame.draw.line(T, (255, 125, 55), (tx + 22, ty - 22), (tx - 22, ty + 22), 4)
            if passo["bar"]:
                self.txt("BARREIRA!", 16, (110, 210, 255), (tx, int(ty - 16 * u_p)), True, True)
            elif passo["dano_real"] > 0 or alvo_u is None:
                d_lbl = passo["dano"] if alvo_u is None else passo["dano_real"]
                self.txt(f"-{d_lbl}", 24, (255, 80, 80), (tx, int(ty - 10 - 24 * u_p)), True, True)
            for nuv, n_dmg, n_bar in passo["nuvens"]:
                nx, ny = self.card_pos.get(id(nuv), (tx - 98, ty))
                pygame.draw.circle(T, (150, 220, 255), (nx, ny), int(22 + 12 * u_p), 3)
                self.txt(
                    "ABSORVEU!" if n_bar else f"ABS -{n_dmg}",
                    15,
                    (170, 230, 255),
                    (nx, int(ny - 18 - 18 * u_p)),
                    True,
                    True,
                )
            if passo["esmagar"] > 0:
                nx, ny = self.nexus_pos.get(id(passo["att"].inimigo), (280, 26))
                self.txt(f"ESMAGAR -{passo['esmagar']}", 18, (255, 155, 55), (nx, int(ny + 18 * u_p)), True, True)
            if passo["cura"] > 0:
                cx_n, cy_n = self.nexus_pos.get(id(passo["att"].dono), (280, 545))
                self.txt(f"+{passo['cura']} FLUXO", 16, (100, 240, 140), (cx_n, int(cy_n - 18 * u_p)), True, True)
        return True

    def _desenhar_painel_lateral(self, drag_u):
        T = self.tela
        p, att = self.eu, self.J[self.vez]
        pygame.draw.rect(T, (24, 20, 36), (1008, 0, 272, 760))
        pygame.draw.line(T, (82, 68, 114), (1008, 0), (1008, 760), 2)
        mx, my = pygame.mouse.get_pos()
        hov_raw = next(((u, w) for u, r, w in self.alvos() if r.collidepoint(mx, my)), None)
        hov = self._vis_carta(hov_raw[0], hov_raw[1]) if hov_raw else drag_u
        if hov:
            self.carta(hov, pygame.Rect(1032, 12, 220, 304))
            y = 324
            st = [f"Tipo: {hov.tipo}"] + ([hov.status()] if hov.status() else [])
            for linha in (
                self.quebra(self.f(13), hov.desc, 246) + st + [f"{k}: {KWD[k]}" for k in sorted(hov.kw)]
            )[:7]:
                self.txt(linha, 13, (222, 222, 234), (1022, y))
                y += 17
        else:
            etapas = {
                Etapa.PRINCIPAL: "SUA VEZ" if att is p else "VEZ DO OPONENTE",
                Etapa.ROCK: "REI DO ROCK",
                Etapa.BLOQUEIO: "BLOQUEIOS",
                Etapa.REVISAO: "REVISÃO DO COMBATE",
            }
            badge = pygame.Rect(1030, 18, 228, 32)
            pygame.draw.rect(T, (40, 32, 60), badge, border_radius=8)
            pygame.draw.rect(T, (150, 120, 60), badge, 1, border_radius=8)
            self.txt(etapas.get(self.sub, ""), 14, (235, 198, 92), badge.center, True, True)
            self.txt("INSPETOR", 14, (215, 195, 130), (1144, 78), True, True)
            self.txt("Passe o mouse sobre", 13, (150, 150, 172), (1144, 108), True)
            self.txt("qualquer carta para ver", 13, (150, 150, 172), (1144, 126), True)
            self.txt("habilidades e palavras-chave.", 13, (150, 150, 172), (1144, 144), True)
        log_r = pygame.Rect(1018, 456, 252, 156)
        pygame.draw.rect(T, (18, 15, 28), log_r, border_radius=8)
        pygame.draw.rect(T, (64, 54, 88), log_r, 1, border_radius=8)
        for i, linha in enumerate([w for msg in LOG for w in self.quebra(self.f(12), msg, 238)][-8:]):
            self.txt(linha, 12, (195, 195, 212), (1025, 463 + i * 18))

    def desenhar_jogo(self):
        T = self.tela
        e, p = self.op, self.eu
        att = self.J[self.vez]
        self.flush_fx()
        sn_anim = None
        if self.anim and self.anim["idx"] < len(self.anim["passos"]):
            idx = self.anim["idx"]
            prog = (pygame.time.get_ticks() - self.anim["t0"]) / self.anim["dur"]
            sn_anim = (
                self.anim["passos"][idx]["sn"]
                if prog >= 0.45
                else (self.anim["passos"][idx - 1]["sn"] if idx > 0 else self.anim["sn0"])
            )
        self._desenhar_zonas_tabuleiro()
        self._desenhar_hud(sn_anim)
        drag_u = (
            self.drag["u"]
            if (self.drag and self.drag["ativo"])
            else (self.drag_bloq["u"] if (self.drag_bloq and self.drag_bloq["ativo"]) else None)
        )
        if self._em_combate_ativo():
            self._desenhar_slots_combate(drag_u)
        j_atq, atq_c, bl_c = self._comb_pares()
        anim_ativo = False
        if self.anim:
            anim_ativo = bool(self._desenhar_animacao_golpe())
        for u, r, w in self.alvos():
            em_comb = anim_ativo and (u in atq_c or u in bl_c.values())
            if em_comb:
                continue
            self.card_pos[id(u)] = r.center
            if u is drag_u:
                ov = pygame.Surface(r.size, pygame.SRCALPHA)
                ov.fill((255, 255, 255, 25))
                T.blit(ov, r.topleft)
                pygame.draw.rect(T, (140, 140, 170), r, 1, border_radius=8)
            else:
                self.carta(self._vis_carta(u, w), r, self.borda(u, w))
                if self.res and (u in atq_c or u in bl_c.values()) and u not in u.dono.mesa:
                    self.morto(r)
                elif (
                    w == "eu"
                    and self.sub == Etapa.PRINCIPAL
                    and not self.atacantes
                    and not self.res
                    and att is p
                    and (not u.pode_atacar or att.atacou_turno)
                    and not PEND
                ):
                    ov = pygame.Surface(r.size, pygame.SRCALPHA)
                    ov.fill((10, 10, 20, 75))
                    T.blit(ov, r.topleft)
        # Indicador de posição na Minha Zona de Combate durante arrasto de ataque
        if self.drag and self.drag["ativo"]:
            mx, my = self.drag["pos"]
            if mx < 1005 and my <= self.R_COMB_EU.bottom + 8:
                atq_tmp = [u for u in self.sel if u in p.mesa and u is not drag_u]
                idx = self._idx_insercao_atq(mx, ignorar=drag_u)
                if atq_tmp:
                    rx = self._rect_slot_comb(p, len(atq_tmp), min(idx, len(atq_tmp) - 1))
                    ix = rx.left - 7 if idx < len(atq_tmp) else rx.right + 7
                else:
                    ix = self.R_COMB_EU.centerx
                pygame.draw.line(T, (255, 195, 70), (ix, self.R_COMB_EU.y + 10), (ix, self.R_COMB_EU.bottom - 10), 4)
        if PEND and PEND[0]["t"] == Pendencia.INVOCACAO:
            pr = pygame.Rect(24, 412, 74, 98)
            self.carta(PEND[0]["u"], pr, (235, 80, 85))
            self.txt("NOVA", 10, (255, 160, 160), (pr.centerx, pr.y - 8), True, True)
        if drag_u is not None:
            px, py = self.drag["pos"] if (self.drag and self.drag["ativo"]) else self.drag_bloq["pos"]
            dr = pygame.Rect(0, 0, int(self.CW * 1.08), int(self.CH * 1.08))
            dr.center = (px, py)
            b_drag = (80, 175, 255) if self.drag_bloq else (255, 195, 75)
            self.carta(drag_u, dr, b_drag)
        self._desenhar_painel_lateral(drag_u)
        self.desenhar_fx()
        if self.perdedor is None:
            if self.anim:
                self.botao(self.B1, "PULAR ANIMAÇÃO", sz=17)
            elif self.res:
                self.botao(self.B1, "CONTINUAR", sz=18)
            elif PEND:
                if PEND[0]["j"] is p:
                    if PEND[0]["t"] == Pendencia.INVOCACAO:
                        self.botao(self.B1, "DESCARTAR NOVO", sz=17)
                    elif PEND[0]["t"] == Pendencia.SACRIFICIO:
                        self.botao(self.B1, "NÃO SACRIFICAR", sz=17, col_at=(150, 75, 185))
            elif self.sub == Etapa.PRINCIPAL and att is p:
                self.botao(
                    self.B1,
                    "JÁ ATACOU" if att.atacou_turno else f"ATACAR ({len(self.sel)})",
                    bool(self.sel) and not att.atacou_turno,
                    18,
                    (185, 105, 35),
                )
                self.botao(self.B2, "FIM DE TURNO", sz=17)
            elif self.sub == Etapa.ROCK and att is p:
                self.botao(self.B1, "BLOQUEIO NORMAL (PULAR)", sz=15, col_at=(140, 75, 195))
            elif self.sub == Etapa.BLOQUEIO and att.oponente is p:
                self.botao(self.B1, "CONFIRMAR BLOQUEIOS", sz=16, col_at=(55, 125, 195))
                self.botao(self.B2, "LIMPAR BLOQUEIOS", sz=16)
            elif self.sub == Etapa.REVISAO and self.decisor() is p:
                self.botao(self.B1, "CONFIRMAR COMBATE", sz=17, col_at=(175, 110, 35))
                if att.oponente is p and self.podebl:
                    self.botao(self.B2, "REFAZER BLOQUEIOS", sz=16)
        else:
            v = self.perdedor is not p
            ov = pygame.Surface((1280, 760), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 190))
            T.blit(ov, (0, 0))
            self.txt(
                "VITÓRIA!" if v else "DERROTA...",
                80,
                (230, 190, 80) if v else (200, 70, 70),
                (640, 340),
                True,
                True,
            )
            if self.motivo:
                self.txt(self.motivo, 22, (220, 220, 230), (640, 400), True)
            self.txt("Clique para voltar ao menu", 22, (220, 220, 230), (640, 440), True)

    def desenhar(self):
        self.tela.fill((18, 16, 26))
        f = self.fase
        if f == Tela.MENU:
            self.tela_menu()
        elif f == Tela.ESCOLHER_DECK:
            self.tela_escolher_deck()
        elif f == Tela.DECK:
            self.tela_deck()
        elif f in Tela.SALAS:
            self.tela_pvp()
        else:
            self.desenhar_jogo()
        self.desenhar_vol()

    def tecla(self, ev):
        if self.fase == Tela.DECK and self.editando_nome:
            self.confirmar_sobrescrever = None
            if ev.key == pygame.K_RETURN:
                self._salvar_deck_atual()
                self.editando_nome = False
            elif ev.key == pygame.K_BACKSPACE:
                self.deck_nome = self.deck_nome[:-1]
            elif ev.unicode and ev.unicode.isprintable() and len(self.deck_nome) < MAX_NOME_DECK:
                self.deck_nome += ev.unicode
            return
        if self.fase != Tela.ENTRAR:
            if ev.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.set_vol(self.vol + 0.05)
            elif ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.set_vol(self.vol - 0.05)
            return
        if ev.key == pygame.K_RETURN:
            self.tentar_entrar()
        elif ev.key == pygame.K_BACKSPACE:
            self.entrada = self.entrada[:-1]
        elif ev.unicode and ev.unicode.isprintable() and len(self.entrada) < 30:
            self.entrada += ev.unicode.upper() if "." not in self.entrada else ev.unicode

    def run(self):
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    salvar_deck(self.deck)
                    self.fechar_rede()
                    return
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3):
                    self.clique(ev.pos, ev.button)
                if ev.type == pygame.MOUSEMOTION:
                    self.mover_mouse(ev.pos)
                if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                    self.soltar_mouse(ev.pos)
                if ev.type == pygame.KEYDOWN:
                    self.tecla(ev)
            self.rede_poll()
            self.desenhar()
            pygame.display.flip()
            self.rel.tick(60)


if __name__ == "__main__":
    if "--imagens" in sys.argv:
        print(lista_imagens())
    else:
        App().run()
