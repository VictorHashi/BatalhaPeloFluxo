"""Feitiços do jogo (feitiços avulsos e base para feitiços de heróis).

Para adicionar um novo feitiço avulso jogável no deck:
1. Defina uma função `def efeito_meu_feitico(jogador): ...`.
2. Adicione `DadosFeitico(nome, custo, desc, cor, efeito_meu_feitico)` à lista `FEITICOS`.
   (Opcional: informe `img="nome_do_arquivo"` ou deixe vazio para usar `slug(nome)`.)

Para alterar o feitiço de um herói específico, ajuste o método `ao_feitico` na classe do herói em `herois.py`.
"""

from cartas_base import DadosFeitico, Feitico  # noqa: F401
from constantes import CARTAS_FEITICO


def comprar_duas(j):
    """Efeito padrão atual dos feitiços de herói: comprar 2 cartas."""
    for _ in range(CARTAS_FEITICO):
        j.comprar()


# Lista de feitiços avulsos colecionáveis no editor de deck (atualmente vazia; heróis viram feitiços em campo)
FEITICOS = []
