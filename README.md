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
  <img src="https://img.shields.io/badge/versão-0.2.0_em_desenvolvimento-orange?style=flat-square" alt="Versão"/>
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
  <a href="#️-tecnologias">Tecnologias</a> •
  <a href="#-decisões">Decisões</a> •
  <a href="#️-roteiro">Roteiro</a>
</p>

---

## 📌 Visão Geral

| ❌ Problema | 💡 Solução | ✅ Resultado esperado |
|---|---|---|
| Cada material precisa de um palete próprio, e o jeito de desenhar muda toda semana (reforços, nº de madeiras, pilhas, garfo da empilhadeira, corrente da ponte rolante) | Uma **rede neural** treinada com os desenhos já feitos propõe o palete a partir das dimensões do material | Proposta pronta para abrir no CAD, em vez de começar do zero |
| O que se aprende com cada problema **não fica guardado**: não existe um manual | Um **manual vivo de regras**: cada aprendizado vira regra escrita, com o motivo e a data | O conhecimento deixa de depender da memória de quem desenha |
| Erros já conhecidos voltam a acontecer | A pessoa **conversa** com o programa ("não fazemos mais assim"), e ele aprende | Cada proposta melhor que a anterior |

## 🧠 Como vai funcionar

```mermaid
flowchart LR
    A[Dimensões do material] --> B[Rede neural]
    R[(Manual vivo de regras)] --> C
    B --> C{Confere com as regras}
    C --> D[Proposta de palete]
    D --> E[Desenho DXF no CAD]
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

## 🛠️ Tecnologias

| Tecnologia | Aplicação no projeto |
|---|---|
| **Python 3.12+** | Linguagem de todo o projeto |
| **Rede neural** (scikit-learn ou PyTorch — escolhida medindo as duas) | Propor a composição e as medidas do palete |
| **PyMuPDF** | Ler carimbo, dimensão do item e cotas dos desenhos em PDF |
| **PySide6** | Interface do Manual de regras (visual "Prancheta azul", modo escuro e claro) |
| **ezdxf** | Ler os desenhos existentes e gerar o desenho novo em DXF |
| **SQLite** | Manual vivo de regras e exemplos |
| **pytest** | Testes automáticos com dados fictícios |
| **Claude Code** | Desenvolvimento assistido por IA |

## 📐 Decisões

As decisões de arquitetura ficam em [`docs/decisoes/`](docs/decisoes/):

- [0001 — Rede neural, local e gratuita](docs/decisoes/0001-rede-neural-local-e-gratuita.md)
- [0002 — Desenhos e dados da empresa ficam fora do GitHub](docs/decisoes/0002-desenhos-da-empresa-fora-do-github.md)

## 🗺️ Roteiro

- [x] **Etapa 0** — Fundação (projeto, testes, decisões)
- [x] **Etapa 1** — Ler os desenhos existentes: o leitor extrai carimbo, dimensão do item e cotas do palete e gera um inventário; só os desenhos completos entram no aprendizado
- [x] **Etapa 2** — Manual vivo de regras: cada regra guarda o quê, o porquê, a origem, a versão e quem salvou; conflito de edição avisado e Lixeira com restauração
- [ ] **Etapa 3** — Base de exemplos (reais + fictícios): leitor da lista de peças por OCR local já pronto; falta montar a base
- [ ] **Etapa 4** — Rede neural que propõe o palete (medida de acerto treino × teste)
- [ ] **Etapa 5** — Gerar o desenho para o CAD
- [ ] **Etapa 6** — Conversa e aprendizado com o uso

---

<p align="center"><b>Do conhecimento que se perdia toda semana a um palete proposto por IA que aprende com cada desenho.</b></p>
