# 0001 — Rede neural, local e gratuita

**Data:** 2026-11-13 · **Situação:** aceita (decisão do usuário)

## Contexto
Cada material da empresa precisa de um palete desenhado no ZWCAD. A composição das madeiras
muda conforme o material: reforços, quantidade de madeiras, quantidade de pilhas, espaço para o
garfo da empilhadeira, distância da corrente da ponte rolante até o fim da madeira… Toda semana
há um aprendizado novo, mas não há onde guardar: **não existe um manual** com as regras.

O objetivo é um programa que, recebendo as **dimensões do material**, **proponha o desenho do
palete** e **aprenda com o uso**: a pessoa diz "isso não faz sentido" ou "não fazemos mais assim
porque deu problema", e a proposta seguinte já sai melhor.

## Decisão
- **Rede neural** (decisão do usuário, 2026-11-13): aprende sozinha as combinações entre as
  medidas do material e as escolhas do desenho, sem que cada combinação precise ser programada.
  Começa pequena (um perceptron de múltiplas camadas); a biblioteca — scikit-learn
  (`MLPClassifier`/`MLPRegressor`) ou PyTorch — é escolhida quando os dados reais estiverem na
  mesa, medindo as duas.
- **De graça e local**: nada de IA paga; nenhum desenho sai do computador.
- **Medir sempre**: separar treino × teste e mostrar o acerto, como no LeitorCertificadosIA.

## Consequências
- Rede neural precisa de **exemplos**: a primeira etapa é juntar os desenhos já feitos (material →
  palete). Com poucos desenhos ela tende a "decorar"; por isso o projeto também terá um gerador de
  exemplos fictícios (como os certificados fictícios do leitor).
- Rede neural é difícil de explicar. Proposta a confirmar na etapa das regras: as **regras
  escritas** (o "manual vivo") ficam por cima da rede — se uma proposta quebrar uma regra
  conhecida, o programa avisa ou corrige. Assim a produção nunca recebe um desenho que repete um
  problema já conhecido.
