# Desenho de Paletes com IA

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Rede_Neural-8A2BE2?style=for-the-badge&logo=databricks&logoColor=white" alt="Rede Neural"/>
  <img src="https://img.shields.io/badge/CAD_(DXF)-E34F26?style=for-the-badge&logo=autodesk&logoColor=white" alt="CAD"/>
  <img src="https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white" alt="pytest"/>
</p>
<p align="center">
  <img src="https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white" alt="Git"/>
  <img src="https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>
  <img src="https://img.shields.io/badge/Claude_Code-D97757?style=for-the-badge&logo=claude&logoColor=white" alt="Claude Code"/>
</p>
<p align="center">
  <img src="https://img.shields.io/badge/área-logística_e_embalagem-blue?style=flat-square" alt="Área"/>
  <img src="https://img.shields.io/badge/tipo-rede_neural-purple?style=flat-square" alt="Tipo"/>
  <img src="https://img.shields.io/badge/custo-gratuito_e_local-success?style=flat-square" alt="Custo"/>
  <img src="https://img.shields.io/badge/versão-0.6.19_em_teste_na_empresa-orange?style=flat-square" alt="Versão"/>
  <img src="https://img.shields.io/badge/idioma-pt--BR-green?style=flat-square" alt="Idioma"/>
</p>

<p align="center">
  Uma <b>rede neural</b> que recebe as dimensões de um material e <b>propõe o desenho do
  palete</b> — e que <b>aprende com o uso</b>: cada "isso não faz sentido" ou "deu problema"
  vira conhecimento, e a próxima proposta já sai melhor.
</p>

<p align="center">
  <a href="#-visão-geral">Visão Geral</a> •
  <a href="#-funcionalidades">Funcionalidades</a> •
  <a href="#-como-vai-funcionar">Como funciona</a> •
  <a href="#-a-rede-neural-por-dentro">A rede neural</a> •
  <a href="#-o-desenho-gerado">O desenho gerado</a> •
  <a href="#️-tecnologias">Tecnologias</a> •
  <a href="#-decisões">Decisões</a> •
  <a href="#️-roteiro">Roteiro</a>
</p>

---

## 📌 Visão Geral

| ❌ Problema | 💡 Solução | ✅ Resultado esperado |
|---|---|---|
| Cada material precisa de um palete próprio, e o jeito de desenhar muda toda semana (reforços, nº de madeiras, pilhas, garfo da empilhadeira, corrente da ponte rolante) | Uma **rede neural** treinada com os desenhos já feitos propõe o palete a partir das dimensões do material | Desenho em PDF pronto para a marcenaria, sem abrir o CAD e sem começar do zero |
| O que se aprende com cada problema **não fica guardado**: não existe um manual | Um **manual vivo de regras**: cada aprendizado vira regra escrita, com o motivo e a data | O conhecimento deixa de depender da memória de quem desenha |
| Erros já conhecidos voltam a acontecer | A pessoa **conversa** com o programa ("não fazemos mais assim"), e ele aprende | Cada proposta melhor que a anterior |

## ✨ Funcionalidades

| Área | O que o programa faz |
|---|---|
| 📐 **Proposta** | Recebe espessura, largura e comprimento da chapa, peso total do pedido, nº de paletes e de pilhas e devolve o palete: tamanho, grade de pilhas, chapas por pilha, altura, peso do palete, madeiras de cima e de baixo, reforços e lista de corte |
| 🧠 **Rede neural** | Escolhe o nº de madeiras e o padrão do reforço a partir de 403 desenhos reais, corrigindo as regras escritas |
| 🎛️ **Ajustes** | Botões **+/− madeira**, **+/− reforço** e **duas madeiras juntas** entre pilhas; cada botão se desliga sozinho quando o próximo passo não mudaria o palete (ex.: todos os vãos já com reforço) |
| 💬 **Conversa com a IA** | A pessoa escreve do seu jeito ("está reforçado demais", "troca o comprimento de 1300 para 1200") e a IA local aplica os ajustes **e as medidas**, refazendo o palete na hora; uma linha do programa conta o que mudou de verdade |
| 📖 **Manual de regras** | Cada aprendizado vira regra escrita (o quê, por quê, origem, versão, quem salvou), com Lixeira, restauração e aviso de edição ao mesmo tempo |
| 📝 **Registrar lição** | Palete que quebrou, fez barriga ou saiu reforçado demais vira regra no manual e exemplo de correção para a rede |
| 🖨️ **Desenho em PDF** | Folha A3 no formato dos desenhos da empresa, com **prévia antes de salvar**: só ao confirmar ela vai para a pasta do cliente e a rede aprende |
| 📦 **Palete embalado** | Vista da carga fechada com fitas, cantoneiras e protetores, **com as mesmas madeiras do palete proposto** |
| 🔁 **Revisão de desenho** | Abre um desenho existente, lê a tabela de revisões por OCR e gera a próxima revisão; a anterior vai para obsoletos |
| 🌗 **Visual** | "Prancheta azul" (fonte Consolas, quadriculado de desenho técnico), modo escuro e claro, sempre em tela cheia |

## 🧠 Como funciona

```mermaid
flowchart LR
    A[Dimensões do material] --> B[Rede neural]
    R[(Manual vivo de regras)] --> C
    B --> C{Confere com as regras}
    C --> D[Proposta de palete]
    D --> E[Desenho PDF na pasta da marcenaria]
    D --> F[Pessoa avalia]
    F -- "não faz sentido / deu problema" --> R
    F -- "desenho aprovado" --> G[(Exemplos)]
    G -- retreino --> B
```

<details>
<summary><b>Por que rede neural?</b></summary>

As escolhas de um palete dependem de **combinações** de medidas (comprimento, largura, peso,
quantidade de pilhas…). Uma rede neural aprende essas combinações sozinha a partir dos exemplos,
em vez de cada uma ser programada à mão. As regras escritas ficam por cima, para que um problema
já conhecido nunca se repita.
</details>

## 🔬 A rede neural por dentro

Uma rede neural é um conjunto de **neurônios artificiais** organizados em **camadas**. Cada
neurônio recebe números, multiplica cada um por um **peso** (o quanto aquela informação importa),
soma tudo e passa o resultado adiante. O "conhecimento" da rede é o conjunto desses pesos — e
eles não são escritos por ninguém: são **ajustados sozinhos** olhando os exemplos.

```mermaid
flowchart LR
    subgraph E["Entrada: o material"]
        E1[Comprimento]
        E2[Largura]
        E3[Espessura]
        E4[Peso]
    end
    subgraph O["Camadas ocultas"]
        O1((n))
        O2((n))
        O3((n))
        O4((n))
    end
    subgraph S["Saída: o palete"]
        S1[Tamanho do palete]
        S2[Posição das madeiras]
        S3[Peso do palete]
        S4[Precisa de reforço?]
    end
    E1 & E2 & E3 & E4 --> O1 & O2 & O3 & O4
    O1 & O2 & O3 & O4 --> S1 & S2 & S3 & S4
```

### Como ela aprende

```mermaid
flowchart LR
    A[Exemplo real:<br/>material + palete desenhado] --> B[Rede propõe um palete]
    B --> C[Compara com o desenho real]
    C --> D[Mede o erro]
    D --> E[Ajusta os pesos<br/>para errar menos]
    E -- repete milhares de vezes --> B
```

1. **Exemplos**: cada desenho já feito vira um par *material → palete* (medidas do item, tamanho
   do palete, cotas das madeiras, peso e reforços).
2. **Tentativa**: a rede recebe as medidas do material e propõe um palete.
3. **Erro**: a proposta é comparada com o palete que foi realmente desenhado.
4. **Ajuste**: os pesos de cada neurônio mudam um pouco na direção que diminui o erro
   (*retropropagação*). Isso se repete milhares de vezes, passando por todos os exemplos.
5. **Prova**: parte dos desenhos (cerca de 20%) **fica de fora do treino** e só é usada no fim,
   para medir o acerto em paletes que a rede nunca viu — é isso que mostra se ela aprendeu o
   critério ou só decorou os exemplos.

<details>
<summary><b>Reforço: o critério que a rede procura</b></summary>

Hoje o reforço entra sem um critério escrito: quando um palete não aguenta o peso, um novo é
desenhado com reforços. Os desenhos com e sem reforço guardam, juntos, a resposta que ninguém
escreveu — a partir de que peso, comprimento ou vão o reforço passa a ser necessário. A rede
aprende essa fronteira a partir dos exemplos e **sugere** o reforço; a decisão continua sendo de
quem desenha. Um palete que quebrou vira lição no manual de regras.
</details>

<details>
<summary><b>Rede neural + manual de regras</b></summary>

A rede aprende tendências a partir dos exemplos, mas pode errar em casos raros. Por isso toda
proposta passa pelo **manual vivo de regras** antes de chegar ao desenho: uma regra escrita
("nunca menos de 3 madeiras para esse comprimento") sempre vence a sugestão da rede. Cada correção
feita no uso alimenta os dois lados — vira regra e vira exemplo para o próximo treino.
</details>

<details>
<summary><b>De onde vêm os exemplos</b></summary>

| Origem | O que fornece |
|---|---|
| Carimbo e cotas do desenho (PDF) | Medidas do item, tamanho do palete, posição das madeiras, peso do palete |
| Lista de peças (OCR local) | Quantidade e comprimento de cada madeira; peças curtas indicam reforço |
| Desenhos obsoletos | Continuam valendo: ficaram assim só porque a medida do material mudou |
| Gerador de exemplos fictícios | Casos de teste, sem nenhum dado real |
</details>

## 🔁 Ciclo de aprendizado

```mermaid
flowchart LR
    P[Proposta] --> A{Pessoa avalia}
    A -- "precisa mais apoio" --> M["+ madeira / + reforço / duas juntas"]
    A -- "reforçado demais" --> N["− madeira / − reforço"]
    M --> P
    N --> P
    A -- "GERAR DESENHO" --> X[(Palete aprovado vira exemplo)]
    X -- "retreino em segundos" --> R[Rede neural]
    R --> P
```

- **+ reforço** troca o reforço pelo próximo padrão que gasta **mais madeira** naquele palete;
  **− reforço**, pelo que gasta menos — nunca mais madeira que o necessário. No limite (todos
  os vãos já com reforço, mínimo de 2 madeiras…), o botão fica desligado e a dica do mouse
  diz o porquê.
- **Várias pilhas lado a lado**: o padrão é **uma madeira no meio, centrada na divisa** entre as
  pilhas (como nos desenhos da empresa); quando não aguenta, **duas madeiras juntas**.
- Cada palete aprovado entra na base com os ajustes feitos e conta mais que um desenho antigo
  no retreino: é a decisão mais nova, conferida por uma pessoa.
- **Registrar lição**: quando um palete quebra, faz barriga ou sai reforçado demais, o
  relato vira **regra no Manual** (o quê, por quê, origem) com o exemplo do que o programa tinha
  proposto e da correção; a correção entra como exemplo e a rede é retreinada.
- **Palete embalado no desenho**: a folha mostra também a carga fechada (fitas de arqueamento,
  cantoneiras e protetores de canto) usando o **desenho real do exemplo de carga fechada mais
  parecido** — 79 exemplos separados do arquivo de regras, traço a traço. Só o comprimento das
  fitas é trocado, pela mesma conta da calculadora de paletes; cada desenho aprovado vira
  exemplo para os próximos.
- **As mesmas madeiras do palete proposto**: a vista embalada é o que a marcenaria e a
  embalagem olham para saber como o palete vai ficar. Os exemplos não dizem quantas madeiras
  têm, então o programa **conta as cavas** desenhadas na ponta de cada madeira, em cada face
  (68 dos 79 exemplos com contagem confiável). Só é usado exemplo com as mesmas madeiras e
  tamanho parecido; sem exemplo assim, o palete fechado é **desenhado a partir da proposta**.
- **Conversa com a IA**: a pessoa escreve do seu jeito ("coloca outra encostada", "gastou
  madeira à toa", "o comprimento é 1200") e uma IA de linguagem **rodando no próprio
  computador** (Ollama) transforma a frase nos mesmos ajustes dos botões ou na troca de uma
  medida do pedido, e o palete sai refeito na hora. Quando o relato vale para outros paletes,
  sugere uma regra, que só entra no manual com a aprovação da pessoa.
  - Cada medida vai para a IA **com o nome** ("LARGURA da chapa 1200 mm; COMPRIMENTO da chapa
    1300 mm"), para ela não confundir uma com a outra.
  - Se a IA disser que fez algo e a proposta não mudou, o programa avisa: "nada mudou no
    palete".
  - Uma **rodinha girando** mostra que a IA está pensando. A IA é carregada na memória ao abrir
    o programa e a parte fixa das instruções fica guardada entre uma pergunta e outra: a
    resposta caiu de 1 a 1,5 minuto para **cerca de 20 segundos** num notebook sem placa de
    vídeo.

<details>
<summary><b>Como o modelo de linguagem foi escolhido</b></summary>

Dois modelos abertos e pequenos (cabem num notebook sem placa de vídeo) foram testados com 8
frases do dia a dia, escritas de um jeito diferente dos exemplos dados à IA:

| Modelo | Acertos | Tempo por resposta |
|---|---|---|
| gemma3:4b | 6 de 8 | ~34 s |
| **qwen3:4b** | **8 de 8** | **~18 s** |

Neste computador a IA escreve cerca de 3,5 palavras por segundo: escrever é a maior parte do
tempo. Por isso o campo da regra só é pedido quando a frase tem cara de regra ("toda",
"sempre", "acima de"…) e a resposta é curta.

A resposta vem num formulário fixo (JSON Schema) e é conferida pelo programa antes de mexer
na proposta.
</details>

- Chapa maior que a maior madeira comprada (3000 mm): o palete fica com 3000 mm e a chapa,
  **centralizada**, passa a mesma medida para cada lado.

## 📄 O desenho gerado

O botão **GERAR DESENHO** entrega a folha A3 no mesmo formato dos desenhos feitos à mão, pronta
para a marcenaria — o CAD deixa de ser necessário (o DXF continua disponível como extra).
Antes de gravar, a folha aparece inteira na tela: **SALVAR NA PASTA** grava e ensina a rede;
**Voltar e corrigir** não grava nada.

```mermaid
flowchart LR
    A[GERAR DESENHO] --> B[Prévia da folha A3]
    B -- "Voltar e corrigir" --> C[Proposta continua na tela]
    B -- "SALVAR NA PASTA" --> D[PDF na pasta do cliente]
    D --> E[(Palete aprovado vira exemplo)]
    E --> F[Rede retreinada]
```

| Parte da folha | O que mostra |
|---|---|
| Vista de cima | Madeiras e reforços em escala, **reforço hachurado**; cotas encadeadas na horizontal e, na vertical, da ponta até a 1ª madeira de baixo e do começo dela até o **fim** de cada uma das outras (como nas horizontais) |
| Vista lateral | Madeira de cima de lado e a ponta das madeiras de baixo com a **cava** (10 × 30 mm) |
| Vista 3D | Palete montado com a cava na ponta das madeiras, reforço com a mesma hachura da vista de cima e setas "N PEÇAS COM X mm" — a lista de corte |
| Palete embalado | Desenho real do exemplo de carga fechada mais parecido **com as mesmas madeiras**, ou desenhado a partir da proposta; fitas, cantoneiras e protetores; comprimento das fitas pela conta |
| Embalagem | Pilhas, chapas, altura, filme plástico (largura do rolo, ou a conta quando o palete é maior) e peso máximo |
| Revisões e carimbo | Tabela de revisões mantida a cada correção; **"Des.: IA"** (quem desenha é o modelo) e o nome de quem aprovou |

```mermaid
flowchart LR
    A["Nº do produto<br/>(ex.: 99-1234)"] --> B["Nº do desenho<br/>50-99-1234"]
    B --> C[Pasta do cliente<br/>pelo código]
    C --> D{Já existe?}
    D -- "não" --> E[Emissão: 50-99-1234.pdf]
    D -- "revisão" --> F["50-99-1234 rev C.pdf"]
    F --> G[Revisão anterior vai para OBSOLETO]
```

- O **número do desenho** sai sozinho do código do item; a folha vai para a pasta do cliente
  que a marcenaria já consulta (clientes menores ficam numa pasta de diversos).
- **Corrigir palete existente**: o desenho antigo é aberto, a tabela de revisões é lida por
  OCR (e conferida pela pessoa) e a nova revisão sai com a próxima letra; a anterior vai para
  a pasta de obsoletos, sem apagar nada.

## 🏭 Na empresa

O programa fica numa **pasta comum da rede**, sem servidor:

```mermaid
flowchart LR
    R["Pasta da rede<br/>(lançador + programa + dados)"] -- "1ª vez e a cada versão nova" --> P[Cópia no PC]
    P -- "abre em ~2 s" --> T[Tela do programa]
    T -- "lê e grava" --> D[("Dados na rede:<br/>regras, rede treinada,<br/>aprovados, desenhos")]
```

- Um **lançador** copia o programa para o computador uma vez por versão e abre a cópia (abrir
  direto da rede seria lento); os dados continuam na rede, iguais para todos.
- O manual de regras é um **SQLite** preparado para pasta de rede: modo de diário tradicional,
  espera quando outro está gravando, transações curtas e **cópia de segurança diária**.
- A rede neural sai treinada só com os desenhos reais da empresa; o que for aprovado no uso
  passa a ensinar a rede, na própria pasta da rede.

## 🛠️ Tecnologias

| Tecnologia | Aplicação no projeto |
|---|---|
| **Python 3.12+** | Linguagem de todo o projeto |
| **scikit-learn** (rede neural MLP) | Propor o nº de madeiras e o padrão do reforço, corrigindo as regras escritas |
| **PyMuPDF** | Ler os desenhos em PDF e gerar a folha A3 nova, em vetor |
| **RapidOCR** | Ler, no próprio computador, a lista de peças e a tabela de revisões dos desenhos |
| **Ollama** (qwen3:4b) | IA de linguagem local para a conversa: nada sai do computador |
| **PySide6** | Interface: proposta, ajustes, conversa e manual de regras (visual "Prancheta azul", modo escuro e claro) |
| **ezdxf** | Ler os desenhos existentes e gerar o desenho novo em DXF |
| **SQLite** | Manual vivo de regras e exemplos |
| **PyInstaller** | Programa empacotado com lançador para a pasta da rede |
| **pytest** | Testes automáticos com dados fictícios (120 testes) |
| **Claude Code** | Desenvolvimento assistido por IA |

## 📐 Decisões

As decisões de arquitetura ficam em [`docs/decisoes/`](docs/decisoes/):

- [0001 — Rede neural, local e gratuita](docs/decisoes/0001-rede-neural-local-e-gratuita.md)
- [0002 — Desenhos e dados da empresa ficam fora do GitHub](docs/decisoes/0002-desenhos-da-empresa-fora-do-github.md)
- [0003 — Dados do pedido entram primeiro pela pessoa; a regressão vem depois](docs/decisoes/0003-entradas-do-pedido-primeiro-pela-pessoa.md)
- [0004 — Rede neural MLP que corrige as regras escritas](docs/decisoes/0004-rede-neural-mlp-corrigindo-as-regras.md)
- [0005 — Ciclo de aprendizado: ajustes na proposta e retreino a cada aprovação](docs/decisoes/0005-ciclo-de-aprendizado-com-ajustes.md)
- [0006 — IA de linguagem local: Ollama com o modelo qwen3:4b](docs/decisoes/0006-ia-de-linguagem-local-qwen3.md)

## 🗺️ Roteiro

- [x] **Etapa 0** — Fundação (projeto, testes, decisões)
- [x] **Etapa 1** — Ler os desenhos existentes: o leitor extrai carimbo, dimensão do item e cotas do palete e gera um inventário; só os desenhos completos entram no aprendizado
- [x] **Etapa 2** — Manual vivo de regras: cada regra guarda o quê, o porquê, a origem, a versão e quem salvou; conflito de edição avisado e Lixeira com restauração
- [x] **Etapa 3** — Base de exemplos: lista de peças lida por OCR local + desenhos do CAD lidos pela geometria; gerador de exemplos fictícios pelas regras (linha de base)
- [x] **Etapa 4** — Rede neural que propõe o nº de madeiras e o padrão do reforço, medida em validação cruzada separada por item (reforço: 54% das regras → 84% da rede)
- [x] **Etapa 5** — Gerar o desenho: DXF para o CAD e PDF A3 no formato dos desenhos da empresa, com revisão de palete existente
- [ ] **Etapa 6** — Aprendizado com o uso
  - [x] Ajustes na proposta (+/− madeira, +/− reforço, duas madeiras juntas entre pilhas) e retreino a cada desenho aprovado
  - [x] Registrar lição: palete que quebrou, fez barriga ou saiu reforçado demais vira regra no manual, e a correção vira exemplo para a rede
  - [x] Conversa com IA de linguagem local (Ollama, modelo escolhido por teste): o relato vira ajuste da proposta ou regra sugerida, que a pessoa aprova
  - [x] Folha igual aos desenhos da empresa (cotas, cava, 3D hachurado, palete embalado) salva na pasta do cliente, com revisões e obsoletos
  - [x] Prévia do desenho antes de salvar; IA que troca medidas e refaz o palete; palete embalado com as mesmas madeiras do proposto
  - [x] Programa na pasta da rede para o primeiro teste com quem desenha os paletes
  - [ ] Ajustes pedidos no teste e desenhos gerados direto na pasta da marcenaria (versão 1.0.0)
- [ ] **Depois** — paletes para trapézios; pedidos chegando por e-mail já viram proposta de palete

---

<p align="center"><b>Do conhecimento que se perdia toda semana a um palete proposto por IA que aprende com cada desenho.</b></p>
