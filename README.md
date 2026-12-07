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
  <img src="https://img.shields.io/badge/versão-0.6.15_em_desenvolvimento-orange?style=flat-square" alt="Versão"/>
  <img src="https://img.shields.io/badge/idioma-pt--BR-green?style=flat-square" alt="Idioma"/>
</p>

<p align="center">
  Uma <b>rede neural</b> que recebe as dimensões de um material e <b>propõe o desenho do
  palete</b> — e que <b>aprende com o uso</b>: cada "isso não faz sentido" ou "deu problema"
  vira conhecimento, e a próxima proposta já sai melhor.
</p>

<p align="center">
  <a href="#-visão-geral">Visão Geral</a> •
  <a href="#-como-vai-funcionar">Como vai funcionar</a> •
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

## 🧠 Como vai funcionar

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
  **− reforço**, pelo que gasta menos — nunca mais madeira que o necessário.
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
- **Conversa com a IA**: a pessoa escreve do seu jeito ("coloca outra encostada", "gastou
  madeira à toa") e uma IA de linguagem **rodando no próprio computador** (Ollama) transforma
  a frase nos mesmos ajustes dos botões; quando o relato vale para outros paletes, sugere uma
  regra, que só entra no manual com a aprovação da pessoa.

<details>
<summary><b>Como o modelo de linguagem foi escolhido</b></summary>

Dois modelos abertos e pequenos (cabem num notebook sem placa de vídeo) foram testados com 8
frases do dia a dia, escritas de um jeito diferente dos exemplos dados à IA:

| Modelo | Acertos | Tempo por resposta |
|---|---|---|
| gemma3:4b | 6 de 8 | ~34 s |
| **qwen3:4b** | **8 de 8** | **~18 s** |

A resposta vem num formulário fixo (JSON Schema) e é conferida pelo programa antes de mexer
na proposta.
</details>

- Chapa maior que a maior madeira comprada (3000 mm): o palete fica com 3000 mm e a chapa,
  **centralizada**, passa a mesma medida para cada lado.

## 📄 O desenho gerado

O botão **GERAR DESENHO** entrega a folha A3 no mesmo formato dos desenhos feitos à mão, pronta
para a marcenaria — o CAD deixa de ser necessário (o DXF continua disponível como extra).

| Parte da folha | O que mostra |
|---|---|
| Vista de cima | Madeiras e reforços em escala, **reforço hachurado**; cotas encadeadas na horizontal e, na vertical, da ponta até a 1ª madeira de baixo e dela até cada uma das outras |
| Vista lateral | Madeira de cima de lado e a ponta das madeiras de baixo com a **cava** (10 × 30 mm) |
| Vista 3D | Palete montado com a cava na ponta das madeiras, reforço com a mesma hachura da vista de cima e setas "N PEÇAS COM X mm" — a lista de corte |
| Palete embalado | Desenho real do exemplo de carga fechada mais parecido, com fitas, cantoneiras e protetores; comprimento das fitas pela conta |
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
| **pytest** | Testes automáticos com dados fictícios |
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
  - [ ] Uso na empresa: gerar direto na pasta da rede
- [ ] **Depois** — paletes para trapézios; pedidos chegando por e-mail já viram proposta de palete

---

<p align="center"><b>Do conhecimento que se perdia toda semana a um palete proposto por IA que aprende com cada desenho.</b></p>
