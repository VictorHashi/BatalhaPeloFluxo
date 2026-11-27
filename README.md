# Ordem do Fluxo

Card game gráfico (pygame) inspirado em *Legends of Runeterra*, com decks de 20 cartas, heróis que evoluem, combate com bloqueios, partidas contra a IA e PvP online por código de sala.

## Como rodar

```bash
pip install pygame
python3 ordem_do_fluxo.py
```

Estrutura de pastas esperada:

```
ordem_do_fluxo.py
assets/
  akkor.png, jesthar.png, ...   <- imagens das cartas
  musica.ogg                    <- música de fundo (ou .mp3 / .wav)
deck_ordem_do_fluxo.json        <- criado automaticamente (seu deck salvo)
```

- **Imagens:** `assets/<nome>.png` (também aceita `.jpg`, `.jpeg`, `.webp`, e a subpasta `assets/lacaios/`). Sem imagem, a carta mostra uma cor com a inicial do nome. Para listar todos os nomes de arquivo esperados: `python3 ordem_do_fluxo.py --imagens`.
- **Nome do arquivo de um lacaio:** nome da carta em minúsculas, sem acento, espaços viram `_` (ex.: `Dragão Filhote` → `dragao_filhote.png`). Heróis usam `akkor`, `jesthar`, `ragnar`, `zephyr`, `keenan`, `michele`. Os esqueletos usam `esqueleto.png`.
- **Música:** toca em loop ao abrir o jogo, com volume inicial de 30%.

---

## Objetivo

Reduzir o **Fluxo** do oponente (a "vida" do jogador) a 0. Cada jogador começa com **20 de Fluxo**.

## Conceitos básicos

| Conceito | Regra |
|---|---|
| Deck | Exatamente **20 cartas** |
| Mão inicial | 4 cartas |
| Compra | 1 carta no início de cada turno |
| Mana | Igual ao número do seu turno (turno 1 = 1 mana, turno 2 = 2...), **máximo 10**. Recarrega todo turno |
| Mesa | No máximo **6 unidades** por jogador |
| Mão | No máximo **7 cartas** |
| Deck vazio | O **cemitério é embaralhado de volta** ao deck. Se o cemitério também estiver vazio, você perde 2 de Fluxo por compra |
| Quem começa | Você (contra a IA) ou o anfitrião da sala (PvP) |

Cada carta mostra: **custo de mana** (círculo azul, canto superior esquerdo), **ataque** (amarelo, embaixo à esquerda) e **vida** (vermelho, embaixo à direita), além das palavras-chave.

### Heróis e lacaios

- **Heróis** (borda dourada) são cartas únicas, com habilidades próprias e que evoluem. Você só pode ter **1 de cada herói em campo** ao mesmo tempo (heróis diferentes podem ser jogados juntos).
- **Lacaios** (borda cinza) são unidades comuns, com efeitos ao entrar ou ao cair.
- **Esqueletos** são *fichas* (summons): ao morrer simplesmente desaparecem, não vão ao cemitério.

### Enjoo de invocação

Uma unidade recém-jogada **não pode atacar no turno em que entra**; só a partir do seu próximo turno.

---

## Como é um turno

1. **Início do turno:** você ganha mana, compra 1 carta e as habilidades de início de turno ativam (ex.: Michele invoca um esqueleto).
2. **Jogar cartas:** clique em uma carta da mão para jogá-la (precisa de mana suficiente).
3. **Atacar:** clique nas suas unidades prontas para selecioná-las (elas sobem) e clique em **ATACAR**. **Só existe 1 combate por turno**: escolha todos os atacantes de uma vez. Depois do combate, o botão vira *COMBATE USADO* e só resta jogar cartas ou encerrar o turno.
4. **Bloqueios:** o defensor escolhe como bloquear (veja abaixo).
5. **Combate:** os combates são resolvidos e o resultado aparece na tela.
6. **FIM DE TURNO:** passa a vez ao oponente.

### Bloqueios

Quando você é atacado, clique em um dos **seus** lacaios (ele fica com borda azul) e depois clique no **atacante** que ele vai bloquear. Regras:

- Cada defensor bloqueia **1 atacante** e cada atacante só pode ser bloqueado por **1 defensor**.
- Atacantes **sem bloqueio** causam seu dano diretamente no Fluxo.
- Se o atacante for o **Rei do Rock** (Jesthar nível 2), o dono dele pode **obrigar** um inimigo enfraquecido a bloqueá-lo. Esse par aparece como **FORÇADO** e não pode ser alterado pelo defensor.
- Atacantes com **Esquivo** só podem ser bloqueados por unidades com Esquivo.
- **LIMPAR BLOQUEIOS** desfaz suas escolhas; **CONFIRMAR BLOQUEIOS** envia a decisão.

### Efeitos "ao atacar"

Alguns heróis (**Akkor** e **Jesthar**) têm efeitos que acontecem **no momento em que o ataque é declarado, antes da fase de bloqueios**. Assim o defensor já escolhe os bloqueios com o campo alterado.

### Confirmação do combate e REFAZER

Depois dos bloqueios aparece uma **tela de revisão** mostrando atacantes, defensores e quem não foi bloqueado.

- **CONFIRMAR COMBATE** resolve tudo.
- **REFAZER** permite escolher de novo:
  - Se **você é o defensor**, volta à escolha de bloqueios.
  - Se **você ataca a IA**, volta à seleção de atacantes (os atacantes continuam marcados). **Fica indisponível** se algum atacante tem efeito ao atacar (Akkor ou Jesthar), pois o efeito já aconteceu.
  - No PvP, quem ataca não tem REFAZER (o ataque já foi declarado); só o defensor pode refazer os bloqueios.
- Depois do resultado, **CONTINUAR** fecha a tela de resumo (que mostra também quais unidades caíram).

### Dano em combate

- Atacante e bloqueador causam dano **ao mesmo tempo** (o bloqueador revida com o próprio ataque). Exceções: **Ataque Rápido** e o primeiro golpe do **Ragnar**.
- A **cura** nunca passa da vida máxima da unidade (nem do Fluxo máximo de 20).
- Unidades com 0 de vida ou menos caem e vão para o cemitério (exceto fichas).

---

## Decisões pendentes

O jogo para e pede uma escolha nestes casos (cartas com **borda vermelha** são as opções):

- **Mesa cheia ao invocar um lacaio** (jogado da mão ou invocado por efeito): clique em um lacaio seu para **substituí-lo** pelo novo (o novo assume o lugar), ou clique em **DESCARTAR NOVO** para matar o recém-chegado. Quem é substituído ou descartado vai ao cemitério (fichas desaparecem), **sem ativar efeitos de morte**.
- **Mão com mais de 7 cartas:** clique em uma carta da mão para descartá-la (vai ao cemitério).

No PvP, o outro jogador espera a sua decisão.

---

## Palavras-chave

| Palavra-chave | Efeito |
|---|---|
| **Esquivo** | Só pode ser bloqueado por unidades com Esquivo |
| **Barreira** | Anula o próximo dano recebido (a barreira some) |
| **Ataque Rápido** | Bate primeiro; se matar o bloqueador, não sofre dano de volta |
| **Esmagar** | O dano que sobra após matar o bloqueador vai para o Fluxo inimigo |
| **Roubo de Vida** | O dano causado cura o seu Fluxo |
| **Letal** | Qualquer dano causado mata o alvo |

---

## Heróis

| Herói | Custo | Atk/Vida | Habilidade |
|---|---|---|---|
| **Akkor Loch** (Bárbaro) | 5 | 5/5 | **Fogo:** ao atacar, causa 1 de dano a todos os inimigos **antes dos bloqueios**. **Fênix:** ao cair pela primeira vez, renasce com **2 de vida**, causa 1 de dano a todos os inimigos de novo e ganha **Esmagar** (uma vez só) |
| **Jesthar** (Bardo) | 3 | 2/3 | **Rock:** ao entrar, todos os inimigos recebem **-1/-0** (sem medo). Ao atacar, **2 inimigos aleatórios** recebem -1/-0. **Nível 2 (Rei do Rock):** sobe quando o ataque de um inimigo cai abaixo de 1; a partir daí, ao atacar, o dono pode **escolher quem o bloqueia** entre os inimigos que receberam -1/-0 naquele turno (se não escolher, o bloqueio é normal) |
| **Ragnar** (Patrulheiro) | 4 | 2/3 | **Golpe duplo:** ataca primeiro, como se tivesse Ataque Rápido, e golpeia de novo na etapa de dano normal (não dá o 2º golpe se o alvo morrer no 1º). **Nível 2:** ao golpear **3 vezes**, vira 3/4 e ganha **Caça**: +1 de dano contra alvos que já sofreram dano (inclusive o Fluxo inimigo, se ele já tomou dano) |
| **Zephyr, o Pequeno** (Caçador de Monstros) | 1 | 2/2 | Começa fraco. Na 1ª morte causada: **+1/+2**. Na 2ª morte: vira **Caçador Lendário 6/7 com Esmagar** |
| **Keenan, o Bruxo** (Bruxo) | 3 | 4/3 | Agressivo e frágil. Ao receber **2 de dano** (acumulado), vira **Bardo** (ataque 2, vida máxima 7, **sem cura**). Como Bardo, sempre que **ataca** dá +1/+1 a todos os aliados |
| **Michele** (Necromante) | 4 | 2/4 | **Invocação:** todo início de turno invoca um Esqueleto 1/1. Ao **ver 3 esqueletos vivos** no seu campo, vira **Rainha dos Ossos** (3/6) e passa a invocar esqueletos 2/2 |

Passe o mouse sobre qualquer carta para ver a descrição, o estado atual (nível, mortes, etc.) e as palavras-chave.

## Lacaios

| Lacaio | Custo | Atk/Vida | Efeito |
|---|---|---|---|
| Demônio do Bacanal | 1 | 1/1 | Esquivo |
| Goblin Batedor | 1 | 1/1 | Ao entrar: compra 1 carta |
| Grifada de Ouro | 2 | 2/3 | Barreira |
| Clérigo de Bahamut | 2 | 2/2 | Ao entrar: cura 1 de vida de todos os aliados |
| Cultista Necromante | 2 | 2/2 | Ao cair: invoca um Esqueleto 1/1 |
| Goblin Kamikaze | 2 | 3/1 | Ao cair: 2 de dano ao Fluxo inimigo |
| Kobold do Rio | 3 | 3/2 | Ataque Rápido |
| Arqueiro hobgoblin | 3 | 2/2 | Ao entrar: 2 de dano em um inimigo aleatório |
| Guarda de Sunspire | 3 | 2/3 | Ao entrar: +1/+1 em um aliado aleatório |
| Assassino | 3 | 4/2 | Esquivo |
| Vampiro Menor | 4 | 3/3 | Roubo de Vida |
| Capitão da Guarda | 4 | 3/4 | Ao entrar: todos os aliados ganham +1 de ataque |
| Mago de Batalha | 4 | 3/3 | Ao entrar: 1 de dano a todos os inimigos |
| Demônio Gorila | 5 | 5/4 | Esmagar |
| Troll da Montanha | 5 | 4/6 | (sem efeito) |
| Dragão Filhote | 6 | 5/5 | Ao entrar: 3 de dano em um inimigo aleatório |
| Lich Menor | 6 | 4/4 | Ao entrar: invoca 2 Esqueletos 1/1 |
| Massa de mortos vivos | 7 | 7/7 | Barreira |

---

## Montando seu deck

Menu principal → **CRIAR / EDITAR DECK**.

- O deck precisa ter **exatamente 20 cartas** para poder jogar.
- Até **3 cópias** de cada herói e **4 cópias** de cada lacaio.
- No máximo **6 heróis no total**, em qualquer combinação (por exemplo, 3 de um e 3 de outro, ou 1 de cada).
- **Clique esquerdo** em uma carta do catálogo adiciona; **clique direito** remove. Clicar em uma linha da lista à direita também remove.
- Botões: **LIMPAR**, **ALEATÓRIO** (gera um deck válido) e **VOLTAR** (salva).
- Cartas que não podem mais ser adicionadas ficam escurecidas; um selo `xN` mostra quantas cópias você já tem.
- O deck é salvo em `deck_ordem_do_fluxo.json`.

Se o deck estiver incompleto, os botões de jogar avisam quantas cartas faltam.

---

## Modos de jogo

### Contra a IA

**JOGAR CONTRA A IA** inicia uma partida contra o "Mestre Sombrio", que usa um deck aleatório. O turno dele é automático: ele joga cartas, pode atacar uma vez e passa a vez.

### PvP (online, por código de sala)

Menu principal → **JOGAR PVP (SALA)**.

**Anfitrião:**
1. Clique em **CRIAR SALA**.
2. Passe o **código** exibido (ex.: `DALS-AAR`) ao outro jogador.
3. Aguarde a conexão. A partida começa sozinha.

**Convidado:**
1. Clique em **ENTRAR EM SALA**.
2. Digite o código e pressione **ENTER** (ou clique em ENTRAR).

O código representa o IP do anfitrião, usando a **porta TCP 5555**:

- **Mesma rede (Wi-Fi/LAN):** o código basta.
- **Pela internet:** o anfitrião precisa liberar a porta **5555** no roteador, e o convidado digita `IP:porta` (por exemplo `200.100.50.25:5555`) no lugar do código. Outra opção é usar uma VPN como ZeroTier, Radmin ou Hamachi e passar o IP dela.

Cada jogador usa o **seu próprio deck**. O anfitrião joga primeiro. Se alguém desconectar, o outro vence.

> Observação: cada computador simula a partida inteira e só as ações trafegam pela rede, então as mãos do oponente existem na memória dos dois lados. A versão não protege contra trapaça.

---

## Guia rápido de interface

| Elemento | Significado |
|---|---|
| Borda **verde** | Carta jogável da mão ou unidade pronta para atacar |
| Borda **laranja** | Atacante selecionado |
| Borda **azul** | Defensor selecionado ou bloqueio escolhido |
| Borda **vermelha** | Opção disponível em uma decisão pendente (substituir / descartar) |
| Borda **roxa** | Inimigo enfraquecido que o Rei do Rock pode escolher como bloqueador |
| Passar o mouse | Mostra a carta ampliada e seus detalhes no painel à direita |
| Painel direito | Carta em destaque, registro das últimas ações e botões de ação |
| Barra de topo/rodapé | Fluxo, mana, tamanho do deck e do cemitério de cada jogador |
| Faixa de aviso | Diz o que fazer agora ("Sua vez", "Aguardando o oponente...", etc.) |

### Botões do painel direito

| Fase | Botão 1 | Botão 2 |
|---|---|---|
| Seu turno | **ATACAR (n)** (vira *COMBATE USADO* depois do combate) | **FIM DE TURNO** |
| Rei do Rock escolhendo | **NÃO ESCOLHER** | n/a |
| Você é atacado | **CONFIRMAR BLOQUEIOS** | **LIMPAR BLOQUEIOS** |
| Revisão do combate | **CONFIRMAR COMBATE** | **REFAZER** |
| Resultado | **CONTINUAR** | n/a |
| Mesa cheia (pendente) | **DESCARTAR NOVO** | n/a |

### Volume

A barra de volume fica no canto inferior esquerdo nos menus e no painel direito durante a partida. Arraste-a com o mouse ou use as teclas `+` e `-` (exceto na tela de digitar o código da sala). O volume inicia em 30%.

---

## Dicas

- Guarde unidades com **Barreira** e **Ataque Rápido** para bloquear atacantes grandes.
- **Jesthar** enfraquece o time inimigo a cada ataque; zere o ataque de alguém para virar o Rei do Rock e escolher quem vai bloqueá-lo.
- Como só há **1 combate por turno**, junte seus melhores atacantes antes de clicar em ATACAR.
- **Letal** e **Esquivo** trocam bem com unidades caras do oponente.
- Com a mesa cheia, pense antes de jogar mais unidades: substituir um lacaio fraco por um forte costuma valer a pena.
- Seu cemitério volta ao deck quando ele acaba, então heróis e lacaios mortos retornam às suas próximas compras.
