"""Lacaios colecionáveis do jogo.

Para adicionar um novo lacaio:
- Acrescente um `DadosLacaio(nome, custo, atk, hp, cor, kw=(...), sabor="...", ao_entrar=Efeito(...), ao_cair=Efeito(...))`
  na lista `LACAIOS` abaixo. A imagem será buscada em `assets/<slug(nome)>.png/.jpg`.
"""

from cartas_base import DadosLacaio, Efeito
from constantes import Palavra, TipoEfeito

LACAIOS = [
    DadosLacaio(
        "Demônio do Bacanal",
        1,
        1,
        1,
        (90, 130, 90),
        kw=(Palavra.ESQUIVO,),
        sabor="Pequeno, esguio e nojento.",
    ),
    DadosLacaio(
        "Grifária de Ouro",
        2,
        2,
        3,
        (120, 120, 150),
        kw=(Palavra.BARREIRA,),
        sabor="Guarda real de Goldcrest.",
    ),
    DadosLacaio("Clérigo de Bahamut", 2, 2, 2, (200, 200, 120), ao_entrar=Efeito(TipoEfeito.CURA, 3)),
    DadosLacaio(
        "Kobold do Rio",
        3,
        3,
        2,
        (150, 100, 60),
        kw=(Palavra.ATAQUE_RAPIDO,),
        sabor="Embosca e dá o primeiro golpe.",
    ),
    DadosLacaio("Arqueiro da horda de Bugrak", 3, 2, 2, (110, 70, 130), ao_entrar=Efeito(TipoEfeito.TIRO, 2)),
    DadosLacaio(
        "Vampiro Menor",
        4,
        3,
        3,
        (150, 40, 60),
        kw=(Palavra.ROUBO_DE_VIDA,),
        sabor="Alimenta-se do Fluxo alheio.",
    ),
    DadosLacaio(
        "Barlgura", 5, 5, 4, (170, 80, 40), kw=(Palavra.ESMAGAR,), sabor="Esmaga tudo que o bloqueia."
    ),
    DadosLacaio(
        "Cemitério de Gnomos", 7, 7, 7, (100, 100, 90), kw=(Palavra.BARREIRA,), sabor="Uma montanha que anda."
    ),
    DadosLacaio("Goblin Batedor", 1, 1, 1, (90, 140, 70), ao_entrar=Efeito(TipoEfeito.COMPRA, 1)),
    DadosLacaio("Cultista Necromante", 2, 2, 2, (90, 40, 100), ao_cair=Efeito(TipoEfeito.INVOCA, 1)),
    DadosLacaio("Goblin Kamikaze", 2, 2, 1, (180, 110, 40), ao_cair=Efeito(TipoEfeito.FLUXO, 2)),
    DadosLacaio("Guarda de Sunspire", 3, 2, 3, (190, 150, 90), ao_entrar=Efeito(TipoEfeito.BUFF, 1)),
    DadosLacaio("Assassino", 3, 4, 2, (50, 50, 70), kw=(Palavra.ESQUIVO,)),
    DadosLacaio("Capitão da Guarda", 4, 3, 4, (100, 130, 180), ao_entrar=Efeito(TipoEfeito.GRITO, 1)),
    DadosLacaio("Mago de Batalha", 4, 3, 3, (80, 100, 200), ao_entrar=Efeito(TipoEfeito.AREA, 1)),
    DadosLacaio("Troll da Montanha", 5, 4, 6, (110, 130, 90)),
    DadosLacaio("Dragão Filhote", 6, 5, 5, (190, 60, 50), ao_entrar=Efeito(TipoEfeito.TIRO, 3)),
    DadosLacaio("Lich Menor", 6, 4, 4, (110, 160, 150), ao_entrar=Efeito(TipoEfeito.INVOCA, 2)),
]
